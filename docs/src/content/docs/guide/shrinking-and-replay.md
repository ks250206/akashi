---
title: 縮小・再現・回帰テスト
description: Akashi における反例の自動縮小、停止理由と Report の見方、seed による replay、JSON ファイルへの保存と regression による回帰固定。
---

ランダムに生成した反例は、そのままでは要素が多すぎたり値が大きすぎたりして原因を追いにくいことがあります。Akashi は反例を見つけた直後に **再現性の確認** と **自動縮小** を行い、最小に近い再現ケースと完全な追跡情報を `Report[T]` にまとめます。

## 実行から縮小完了までの流れ

`check`（および非同期の `check_async`）は次の手順で進みます。

1. **試行ループ**：`Config.seed` から導いた乱数で値を生成し、`Discard` を除いた有効試行数が `Config.trials` に達するまで判定関数を呼び出します。`Discard` が `Config.discards` を超えると `Stop.TooManyDiscards` で終了します。
2. **不安定性の検査**：最初の `Fail(kind, detail)` を検出したら、**まったく同じ入力値で判定関数をもう 1 回評価** します。結果が変わった場合は非決定的なテストと判断し、縮小を行わずに `Stop.Unstable` を返します。
3. **同じ失敗分類を保つ貪欲縮小**：現在の反例から縮小候補を順に評価し、`Fail(kind, _)` の第 1 引数 **`kind` が一致する候補** を採用してその候補から探索を再開します。別の分類の失敗（`Fail("other", _)`）や `Pass` / `Discard` は採用しません。
4. **停止判定**：採用できる候補が尽きたら `Stop.Exhausted`、縮小時の判定回数が `Config.budget` に達したら `Stop.Budget` で停止します。

:::note
縮小は貪欲探索であり、**大域的な最小性は保証しません**。また `Config.budget` は縮小中の **判定関数呼び出し回数** に対する上限であり、候補の構築コストや最初の失敗の再評価回数は含まれません。候補をすべて調べ尽くした直後に上限と一致した場合は `Exhausted` になります。
:::

## 停止理由（`Stop`）の読み分け

テストの成否は必ず `report.stop` で判定してください。**成功は `Stop.Passed` のみ** です。

| 停止理由 | 意味 | 主な対処 |
| --- | --- | --- |
| `Passed` | `trials` 回の有効試行すべてが `Pass` だった | テスト成功 |
| `TooManyDiscards` | `filter` 拒否や判定の `Discard` が `discards` 上限を超えた | フィルタ条件を緩めるか、`int_range` / `map` 等で有効値を直接生成する |
| `Unstable` | 最初の失敗を同じ入力で再評価したら結果が変わった | 判定関数内の外部状態・時刻・乱数依存を取り除く |
| `Exhausted` | 同じ失敗分類を保つ縮小候補をすべて調べ尽くした | `report.minimal` を原因調査・回帰ケース化に使う |
| `Budget` | 縮小判定回数が `Config.budget` に達して打ち切った | 必要なら `budget` を増やして再実行する |

## 型ごとの縮小の仕組み

### 整数（`smaller` / `integers` / `int_range`）

`smaller(x)` は `0` を先頭に、`x` を 2 で割り続けた値（絶対値が小さい方向）と、`x - half`（しきい値バグを見つけるため現在の値に下から近づく方向）を候補にします。`Int.MIN` でも絶対値計算でオーバーフローしないよう実装されています。`int_range(low, high)` では区間内で最も `0` に近い値（`low > 0` なら `low`、`high <= 0` なら `high - 1`、それ以外は `0`）に向かって縮小します。

### 浮動小数点数（`floats` / `floats32`）

区間内で `0.0` に最も近い許容値（`low > 0.0` なら `low`、`high <= 0.0` なら `high` 未満の最大表現可能値、それ以外は `0.0`）を起点に、元の値に向かって二分的に候補を並べます。`floats32` では `F32` の丸め精度に合わせて重複ステップを打ち切ります。

### 配列（`arrays()` と `array_of` の違い）

配列の縮小候補は、判定に必要な子から **遅延構築** されます（独自の `strategy` に渡す `shrink` 関数は従来どおり配列を一括生成します）。

1. **連続区間の削除**：削除幅を配列長から半分ずつ縮めながら連続区間を削除します（`array_of` では `minimum` 未満にはしません）。
2. **各要素の縮小**：先頭要素から順に要素自身の縮小候補を試します。
3. **重複値の一括縮小（`arrays()`・`simplify` のみ）**：配列内に 2 回以上現れる同じ整数をまとめて同時に縮小します。

この 3 段階により、「重複要素を消してしまう誤った関数」で `[8, 3, 8, 4]` が反例として見つかった場合、`[8, 3, 8, 4]` → `[8, 8]` → `[0, 0]` のように重複を保った最小例へ縮みます。一方、`array_of` は要素型に `Eq` を要求しないため、手順 1・2 のみを行います。

### 分岐（`one_of` / `frequency`）と再帰（`recursive`）

`one_of` と `frequency` は、選ばれた枝よりも前にある **重みが正（`> 0.0`）の枝** を先に試してから、選ばれた枝の内部を縮小します。`recursive` は各段階で基底戦略を先頭に配置するため、浅い構造へ向かって縮小します。

### 状態遷移テスト（`stateful`）

```shiki
import akashi as a

@test fn bounded_counter() {
  let actions = a.array_of(a.int_range(1, 4).unwrap(), 0, 8).unwrap()
  let report = a.stateful(
    actions,
    a.Config { seed: 3, .. },
    0,
    fn(n: Int, x: Int) -> Result[Int, a.Verdict] { Ok(n + x) },
    fn(n: Int) { if n > 2 { a.Fail("limit", "") } else { a.Pass } },
  ).unwrap()
  assert report.minimal.is_some()
  assert report.minimal.unwrap().len() <= 3
}
```

`stateful` は操作列の候補ごとに **必ず初期状態 `initial` からやり直します**。

- 操作を 1 つも適用する前に、まず初期状態に対して `invariant_fn(initial)` を検査します。
- `step(model, action)` が `Ok(next)` を返すと状態を更新して `invariant_fn(next)` を検査します。
- `step` が `Err(a.Pass)` を返すと状態を変えずに次の操作へ進みます。
- `step` が `Err(a.Discard)` を返すと操作列全体を破棄します（途中ステップを削除した結果、後続の前提条件が崩れた縮小候補を安全に除外できます）。

### 縮小経路の例（`examples/routes`）

`examples/routes/src/main.shiki` では「パス全体を先にデコードしてから `/` で分割する」誤った処理を `seed: 42` で検査すると、5 区間の入力から 1 区間に減り、セグメント内容も `%会aa/` → `aa/` → `a/` → `/` と縮んで最終的に `/%2F`（`minimal: Some(["/"])`）に到達します。採用されたすべてのステップは `report.path` に記録されています。

## `Report[T]` と `message`

`check`・`check_async`・`stateful`・`regression` が返す `Report[T]` には再現と診断に必要な情報がすべて含まれます。

- `original: Option[T]`：最初に失敗した入力値（`Passed` や `TooManyDiscards` では `None`）。
- `minimal: Option[T]`：縮小後の最小反例（`path` の末尾要素）。
- `path: Array[T]`：`original` から `minimal` までに採用された縮小経路の配列。
- `verdict: Verdict`：最終的に記録された判定結果。
- `trial: Int` / `discarded: Int` / `evaluations: Int`：失敗した試行番号、破棄回数、縮小時の評価回数。
- `config: Config` / `version: String`：実行時の設定と生成器の版名。

`a.message(report)` を使うと、テスト失敗ログ向けの 1 行要約を取得できます。

```text
<detail> (<reason>) <version> seed=<seed> trial=<trial> shrinks=<evaluations>
```

## シードによる再現（`replay`）

`replay(strategy, report)` は `report.config` の `seed`・`size` と `report.trial` を使って、`report.original` とまったく同じ入力値を再生成します。

```shiki
let strategy = a.arrays()
let report = a.check(strategy, a.Config { seed: 7, .. }, duplicate).unwrap()
let original = a.replay(strategy, report).unwrap()
assert Some(original) == report.original
```

`replay` は次のいずれかに該当する場合、`Err` を返します。

- `report.original` が `None` である（失敗していない `Report`）。
- `strategy.version != report.version`（生成器の構成・版名が異なる）。
- `report.trial < 1`、または `report.config` が不正。
- 該当試行の値が `filter` で破棄された（`Err("discarded replay")`）。

:::tip
生成ロジックやフィルタ条件を変更したときは、必ず戦略の版名（`version`）も更新してください。版名を更新しておけば、以前の `Report` と不整合な生成器で `replay` した際に即座に `Err("incompatible replay")` として検出できます。
:::

## 反例の保存と回帰テスト（`save` / `load` / `regression`）

生成器の仕様や乱数系列が変わっても過去のバグを確実に検出し続けるには、縮小した具体値を JSON ファイルに固定するのが確実です。保存・読込の対象は `Codec` トレイトを実装する型（JSON 変換可能な型）です。

### 単発の保存と読込（`save` / `load`）

```shiki
import akashi as a
import std.fs

async fn save_counterexample() -> Result[Unit, String] effects { Async, FileSystem } {
  if !await fs.exists("example.json")? {
    let r = a.check(a.arrays(), a.Config { seed: 7, .. }, property)?
    (await a.save("example.json", r.minimal.ok_or("expected a counterexample")?))?
  }
  let xs: Array[Int] = await a.load("example.json")?
  assert property(xs) == a.Fail("length", "duplicate lost")
  Ok(())
}
```

### 回帰ファイルと連携するテスト（`regression`）

`regression(path, strategy, config, prop)` は、保存済み回帰ケースの再実行と新規反例の自動追記を 1 関数にまとめています。

```shiki
import akashi as a

async fn run_regression() -> Result[Unit, String] effects { Async, FileSystem } {
  let report = await a.regression(
    "cases.json",
    a.arrays(),
    a.Config { seed: 7, .. },
    property,
  )?
  assert report.minimal == Some([0, 0])
  Ok(())
}
```

`regression` の動作仕様は次のとおりです。

1. `path` が存在する場合、JSON 配列（`Array[T]`）として読み込み、先頭から順に `prop` で判定します。
2. 保存済みケースが `Fail`（`Pass` でも `Discard` でもない）を返したら、同じ値で 1 回再確認します。再現すれば `Stop.Exhausted`、再現しなければ `Stop.Unstable` として即座に `Report` を返します（このとき `version` は `"regression/" + index`、`trial` は `1`、`evaluations` は `0`、`original` と `minimal` はその保存値になります）。
3. すべての保存済みケースが通過したら、通常の `check(strategy, config, prop)` を実行します。
4. 新しい安定した反例（`minimal.is_some() && stop != Unstable`）が見つかり、同じ JSON 表現のケースがまだ登録されていなければ、配列末尾に追記してファイルへ書き戻します。

:::caution
`regression` は新規ファイル作成時に `create`、既存ファイル更新時に `fs.replace_text`（`modify` 権限）を使用します。Shiki の権限ポリシーファイル（`policy.json`）を使う場合は次のように `read`・`create`・`modify` を許可してください。また、**同じ回帰ファイルを複数プロセスから同時に更新しないでください**。

```json
{"files":{"root":".","allow":["read","create","modify"]}}
```
:::

## 次に読むページ

- [API リファレンス](../../reference/api/)：`check`・`check_async`・`stateful`・`replay`・`regression` を含む全公開 API の詳細仕様
