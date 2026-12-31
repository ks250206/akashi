---
title: API リファレンス
description: akashi モジュール（src/lib.shiki）が公開するすべての型・列挙型・構造体・関数の完全リファレンス。
---

`akashi` パッケージ（`src/lib.shiki`）が公開するすべての `pub` シンボル（5 型・38 関数）の一覧です。利用時は `import akashi as a` のように読み込みます（独自生成器で `Rng` 型を参照する場合は `import std.random` も併記します）。

## コア型

### `Verdict`

```shiki
pub enum Verdict {
  Pass,
  Discard,
  Fail(String, String),
}
```

判定関数が返す評価結果です。

| バリアント | 説明 |
| --- | --- |
| `Pass` | 入力が性質を満たした |
| `Discard` | 前提条件外のため試行対象から除外する |
| `Fail(kind, detail)` | 性質違反。縮小時は第 1 引数 `kind` の一致を保つ候補だけを採用する |

---

### `Stop`

```shiki
pub enum Stop {
  Passed,
  TooManyDiscards,
  Unstable,
  Exhausted,
  Budget,
}
```

テスト実行が終了した理由を表します。成功は `Passed` のみです。

| バリアント | 説明 |
| --- | --- |
| `Passed` | `Config.trials` 回の有効試行すべてに合格した |
| `TooManyDiscards` | 破棄回数が `Config.discards` を超えた |
| `Unstable` | 失敗した入力を再評価したところ結果が一致しなかった |
| `Exhausted` | 同じ失敗分類を保つ縮小候補が尽きた（または保存済み回帰ケースが再現した） |
| `Budget` | 縮小時の判定評価回数が `Config.budget` に達した |

---

### `Config`

```shiki
pub struct Config {
  pub seed: Int,
  pub trials: Int = 100,
  pub size: Int = 16,
  pub discards: Int = 100,
  pub budget: Int = 500,
}
```

テスト実行・サンプル生成・再現に共通する設定構造体です。実行時に `trials > 0`、`0 <= size <= 128`、`discards >= 0`、`budget >= 0` が検証され、違反すると `Err` になります。

---

### `Report[T]`

```shiki
pub struct Report[T] {
  pub config: Config,
  pub version: String,
  pub trial: Int,
  pub discarded: Int,
  pub original: Option[T],
  pub minimal: Option[T],
  pub verdict: Verdict,
  pub path: Array[T],
  pub evaluations: Int,
  pub stop: Stop,
}
```

テスト実行の結果と再現情報を保持する構造体です。

| フィールド | 説明 |
| --- | --- |
| `config` | 実行時に使った `Config` |
| `version` | 使用した `Strategy[T]` の版名（`regression` の保存済み失敗時は `"regression/<index>"`） |
| `trial` | 最後に実行した試行番号（1 始まり、`Discard` を含む） |
| `discarded` | 破棄された試行の累計回数 |
| `original` | 最初に検出した反例（失敗がなければ `None`） |
| `minimal` | 縮小後の最小反例（`path` の最後の要素、失敗がなければ `None`） |
| `verdict` | 最後に記録された `Verdict` |
| `path` | `original` から `minimal` まで採用された反例の推移配列 |
| `evaluations` | 縮小フェーズで判定関数を評価した回数 |
| `stop` | 停止理由（`Stop`） |

---

### `Strategy[T]`

```shiki
pub struct Strategy[T] {
  pub version: String,
}
```

値 `T` の生成と縮小をひとまとめにした戦略型です（内部の生成関数は非公開）。`version` は `replay` 時の整合性チェックに使われます。

---

## テスト実行と検証

### `check`

```shiki
pub fn check[T](s: Strategy[T], c: Config, prop: fn(T) -> Verdict) -> Result[Report[T], String]
```

同期の純粋な判定関数 `prop` でプロパティベーステストを実行します。最初の失敗を再評価して再現性を確認し、同じ失敗分類（`Fail(kind, _)` の `kind`）を保つ縮小候補を最大 `c.budget` 回まで探索します。`c` が不正な場合のみ `Err` を返します。

---

### `check_async`

```shiki
pub async fn check_async[T](
  s: Strategy[T],
  c: Config,
  prop: async fn(T) -> Verdict effects { Async | e },
) -> Result[Report[T], String] effects { Async | e }
```

非同期の判定関数 `prop` を直列に実行する `check` の非同期版です。失敗時の再評価や縮小で同じ入力系統が繰り返し実行されるため、入力ごとに状態を初期化してください。

---

### `stateful`

```shiki
pub fn stateful[M, A](
  actions: Strategy[Array[A]],
  c: Config,
  initial: M,
  step: fn(M, A) -> Result[M, Verdict],
  invariant_fn: fn(M) -> Verdict,
) -> Result[Report[Array[A]], String]
```

操作列 `Array[A]` を生成して状態遷移モデル `M` をテストします。候補ごとに `initial` から開始して `invariant_fn(initial)` を検証し、各操作で `step(model, action)` を適用します。

- `Ok(next)`：状態を `next` に更新し、`invariant_fn(next)` を検証します。
- `Err(Pass)`：状態を変えずに次の操作へ進みます。
- `Err(Discard)` / `Err(Fail(..))`：その `Verdict` を返して操作列の評価を終了します。

---

### `regression`

```shiki
pub async fn regression[T: Codec](
  path: String,
  s: Strategy[T],
  c: Config,
  prop: fn(T) -> Verdict,
) -> Result[Report[T], String] effects { Async, FileSystem }
```

`path` に保存済みの JSON 配列ケース（`Array[T]`）があれば先に評価し、すべて通過した場合に `check(s, c, prop)` を実行します。

- 保存済みケースが失敗した場合、1 回再評価して再現すれば `Exhausted`、再現しなければ `Unstable` を即座に返します。
- 新規の安定反例（`minimal.is_some() && stop != Unstable`）が見つかり、同じ JSON が未登録であれば配列に追記して保存します（既存ファイル更新には `fs.replace_text` を使うため `modify` 権限が必要です）。

---

## 再現・報告・永続化

### `replay`

```shiki
pub fn replay[T](s: Strategy[T], report: Report[T]) -> Result[T, String]
```

`report.config`（`seed`・`size`）と `report.trial` を使い、`report.original` を再生成します。`report.original` が `None`、`s.version != report.version`、または `report.trial < 1` の場合は `Err("incompatible replay")` を、該当試行がフィルタで破棄された場合は `Err("discarded replay")` を返します。

---

### `message`

```shiki
pub fn message[T](r: Report[T]) -> String
```

`Report[T]` をテストログ向けの 1 行文字列へ整形します。形式は `<detail> (<reason>) <version> seed=<seed> trial=<trial> shrinks=<evaluations>` です。

---

### `save`

```shiki
pub async fn save[T: Codec](path: String, value: T) -> Result[Unit, String] effects { Async, FileSystem }
```

`value` を `Json.encode` で文字列化し、`path` へ書き込みます。

---

### `load`

```shiki
pub async fn load[T: Codec](path: String) -> Result[T, String] effects { Async, FileSystem }
```

`path` のテキストを読み込み、`Json.decode` で型 `T` にデコードします。

---

## サンプル確認・分布・カバレッジ

### `examples`

```shiki
pub fn examples[T](s: Strategy[T], c: Config) -> Result[Array[T], String]
```

戦略 `s` からフィルタ通過済みの有効な値を `c.trials` 件生成して返します。破棄回数が `c.discards` を超えると `Err("discard limit")` を返します。

---

### `distribution`

```shiki
pub fn distribution[T](s: Strategy[T], c: Config, classify: fn(T) -> String) -> Result[Map[String, Int], String]
```

`examples(s, c)` で生成した各値を `classify` で分類し、ラベルごとの出現件数を `Map[String, Int]` で返します。

---

### `coverage`

```shiki
pub fn coverage(counts: Map[String, Int], name: String, minimum: F64) -> Result[Unit, String]
```

`counts` 全体に対する `name` の割合が `minimum` 以上であることを検査します。

- `minimum` が有限でない、または `0.0..=1.0` の範囲外：`Err("expected fraction in [0,1]")`
- 負の件数がある：`Err("negative coverage count")`
- 合計件数がオーバーフロー：`Err("coverage count overflow")`
- 合計が `0` または割合が `minimum` 未満：`Err("insufficient coverage: " + name)`

---

## 基本生成器

### `booleans`

```shiki
pub fn booleans() -> Strategy[Bool]
```

`true` と `false` を均等に生成します（版名 `"bool/1"`）。`true` は `[false]` に縮小します。

---

### `integers`

```shiki
pub fn integers() -> Strategy[Int]
```

`Config.size` に従い `-size..=size` の整数を生成します（版名 `"int/1"`）。縮小には `smaller` を使用します。

---

### `int_range`

```shiki
pub fn int_range(low: Int, high: Int) -> Result[Strategy[Int], String]
```

半開区間 `[low, high)` の整数を生成します（版名 `"int/1/<low>/<high>"`）。`low >= high` または乱数範囲として不正な場合は `Err("invalid half-open range")` を返します。区間内で `0` に最も近い値へ向かって縮小します。

---

### `floats`

```shiki
pub fn floats(low: F64, high: F64) -> Result[Strategy[F64], String]
```

有限な半開区間 `[low, high)` の `F64` を生成します（版名 `"float/2/<low>/<high>"`）。非有限値や `low >= high` は `Err("invalid float bounds")` を返します。区間内で `0.0` に最も近い許容値へ向かって二分縮小します。

---

### `floats32`

```shiki
pub fn floats32(low: F64, high: F64) -> Result[Strategy[F32], String]
```

半開区間 `[low, high)` に含まれる `F32` を生成します（版名 `"f32/2/<low>/<high>"`）。`F32` 最大範囲外は `Err("range outside F32")`、区間内に `F32` が 1 つも存在しない場合は `Err("no F32 in interval")` を返します。

---

### `float_edges`

```shiki
pub fn float_edges() -> Strategy[F64]
```

`[0.0, -0.0, 1.0, -1.0, F64.MAX, -F64.MAX, F64.INFINITY, F64.NEG_INFINITY, F64.NAN]` の境界値から均等に選択します（版名要素 `"f64-edges/1"`）。

---

### `text_from`

```shiki
pub fn text_from(alphabet: String, minimum: Int, maximum: Int) -> Result[Strategy[String], String]
```

`alphabet` に含まれる文字（`Char`）から、文字数 `minimum..=maximum` の文字列を生成します。`alphabet` が空の場合は `Err("empty text alphabet")`、長さ境界が不正な場合は `Err("invalid array bounds")` を返します。

---

### `string`

```shiki
pub fn string(minimum: Int, maximum: Int) -> Result[Strategy[String], String]
```

ASCII 英数字・空白・記号（`-_.,/`）・日本語（`あ漢字`）・`éΩ🙂`・結合文字（`\u{301}`）・改行・タブを含む既定の文字集合で `text_from` を呼び出します。

---

## コレクション・複合型生成器

### `arrays`

```shiki
pub fn arrays() -> Strategy[Array[Int]]
```

長さ `0..=size` の整数配列を生成します（版名 `"array/1"`）。連続区間削除・要素縮小に加え、同じ整数値の一括縮小を行います。

---

### `array_of`

```shiki
pub fn array_of[T](s: Strategy[T], minimum: Int, maximum: Int) -> Result[Strategy[Array[T]], String]
```

戦略 `s` から長さ `minimum..=maximum` の配列を生成します。`minimum < 0 || maximum < minimum || maximum > 65536` の場合は `Err("invalid array bounds")` を返します。要素の等価性を仮定せず、連続区間削除と各要素の縮小を行います。

---

### `sets`

```shiki
pub fn sets[T: Eq + Hash](s: Strategy[T], max_size: Int) -> Result[Strategy[Set[T]], String]
```

`array_of(s, 0, max_size)` から要素を集めて `Set[T]` を生成します。`max_size` は重複除去前の要素数上限です。

---

### `dictionaries`

```shiki
pub fn dictionaries[K: Eq + Hash, V](
  keys: Strategy[K],
  values: Strategy[V],
  max_size: Int,
) -> Result[Strategy[Map[K, V]], String]
```

`array_of(pair(keys, values), 0, max_size)` から `Map[K, V]` を生成します。`max_size` は重複除去前の件数上限で、同一キーが出現した場合は後の値を採用します。

---

### `pair`

```shiki
pub fn pair[A, B](a: Strategy[A], b: Strategy[B]) -> Strategy[(A, B)]
```

2 つの戦略からタプル `(A, B)` を生成します。第 1 要素の縮小候補、続いて第 2 要素の縮小候補を試します。

---

### `optional`

```shiki
pub fn optional[T](s: Strategy[T]) -> Strategy[Option[T]]
```

50% の確率で `None`、50% の確率で `Some(x)` を生成します。`Some(x)` はまず `None` へ縮小を試み、その後に `x` を縮小します。

---

### `results`

```shiki
pub fn results[A, B](a: Strategy[A], b: Strategy[B]) -> Strategy[Result[A, B]]
```

`Ok(x)` と `Err(y)` を均等に生成します（内部で `one_of` を使用）。`Ok` が先行枝のため、`Err` からも `Ok` 側への縮小を試みます。

---

## 定数・選択・変換・再帰コンビネータ

### `just`

```shiki
pub fn just[T](value: T, version: String) -> Strategy[T]
```

乱数状態を変えず常に `value` を返す定数戦略を作ります（版名 `"constant/" + version`、縮小候補なし）。

---

### `sampled_from`

```shiki
pub fn sampled_from[T](xs: Array[T], version: String) -> Result[Strategy[T], String]
```

配列 `xs` から均等に 1 要素を選びます。空配列の場合は `Err("empty sample population")` を返します。配列の先頭側（インデックス `0`）に向かって縮小します。

---

### `one_of`

```shiki
pub fn one_of[T](choices: Array[Strategy[T]]) -> Result[Strategy[T], String]
```

複数の戦略 `choices` から均等に 1 つを選択します。縮小時は先行する戦略を先に試します（内部で全重み `1.0` の `frequency` を呼び出します）。

---

### `frequency`

```shiki
pub fn frequency[T](weights: Array[F64], choices: Array[Strategy[T]]) -> Result[Strategy[T], String]
```

重み `weights` に応じて `choices` から戦略を選択します。配列長が不一致、または重みが不正な場合は `Err("invalid weights or choices")` を返します。縮小時は選択枝より前で重みが正（`> 0.0`）の候補を先に試します。

---

### `map`

```shiki
pub fn map[A, B](s: Strategy[A], version: String, f: fn(A) -> B) -> Strategy[B]
```

戦略 `s` の出力を関数 `f` で変換します（版名 `s.version + "/map:" + version`）。変換前の縮小候補構造を保持し、`filter` で拒否された値には `f` を適用しません。

---

### `flat_map`

```shiki
pub fn flat_map[A, B](s: Strategy[A], version: String, f: fn(A) -> Strategy[B]) -> Strategy[B]
```

外側の戦略 `s` の生成値に応じて内側の戦略を動的に構築します（版名 `s.version + "/bind:" + version`）。縮小時は外側の値を固定して内側のみ縮小します。

---

### `filter`

```shiki
pub fn filter[T](s: Strategy[T], version: String, predicate: fn(T) -> Bool) -> Strategy[T]
```

`predicate` を満たす値だけを通す戦略を作ります（版名 `s.version + "/" + version`）。生成時だけでなく縮小候補にも同じ述語を適用します。

---

### `such_that`

```shiki
pub fn such_that[T](s: Strategy[T], version: String, predicate: fn(T) -> Bool) -> Strategy[T]
```

`filter(s, version, predicate)` の別名です。

---

### `recursive`

```shiki
pub fn recursive[T](
  base: Strategy[T],
  depth: Int,
  extend: fn(Strategy[T]) -> Strategy[T],
) -> Result[Strategy[T], String]
```

`base` を基底として最大 `depth` 階層まで再帰戦略を構築します。`depth < 0 || depth > 16` は `Err("invalid recursion depth")` を返します。各階層は `one_of([base, extend(prev)])` で合成され、版名には各階層の定義を 1 度だけ記録します。

---

## カスタム戦略と縮小ヘルパー

### `strategy`

```shiki
pub fn strategy[T](
  version: String,
  generate: fn(random.Rng, Int) -> (T, random.Rng),
  shrink: fn(T) -> Array[T],
) -> Strategy[T]
```

版名・生成関数・縮小関数から独自の `Strategy[T]` を構築します。

---

### `smaller`

```shiki
pub fn smaller(x: Int) -> Array[Int]
```

整数 `x` に対する縮小候補配列を返します。`0` の場合は空配列を返し、それ以外は `0`、半減列、および `x` へ下から近づく候補を順に返します。`Int.MIN` でもオーバーフローしません。

---

### `simplify`

```shiki
pub fn simplify(xs: Array[Int]) -> Array[Array[Int]]
```

整数配列 `xs` に対する縮小候補配列を返します。連続区間の削除、各要素への `smaller` 適用、重複整数の一括縮小の順に候補を構築します。独自戦略で配列縮小を再利用したいときに使用します。
