---
title: 導入とはじめの一歩
description: Akashi をプロジェクトに追加し、最初のプロパティベーステストと @test / std.test との連携を行う手順。
---

**Akashi（証）** は、Shiki で再現可能なプロパティベーステストと反例の自動縮小を行うライブラリです。外部パッケージに依存せず、Shiki 標準ライブラリの `std.random`・`std.fs`・`std.bytes` だけで動作します。

- **性質に基づく探索**：手作業でテストケースを並べる代わりに、生成器（`Strategy[T]`）で多数の入力を生成し、期待する性質（不変条件）を検査します。
- **反例の自動縮小**：失敗する入力を見つけたら、同じ失敗分類を保ったまま読みやすい小さな反例へ自動で縮めます。
- **決定的な再現と回帰固定**：`seed` と生成器の版名から元の反例を復元（`replay`）でき、縮小後の具体値を JSON ファイルに保存して回帰テスト（`save` / `load` / `regression`）に組み込めます。

:::note
Akashi（v0.2.0、Edition 2026）は [Shiki 0.14.0](https://github.com/ks250206/shiki-lang/releases/tag/v0.14.0) の Linux 環境（Interpreter / Native）で動作確認されています。テストの成功は指定した入力集合についての結果であり、数学的な定理証明とは区別されます。
:::

## インストールと `shiki.toml` の設定

利用側のプロジェクトから隣のディレクトリにある `akashi` を追加するには、`shiki add` を使います。

```sh
shiki add akashi --path ../akashi
```

`shiki.toml` には `[dependencies]` が次のように記述されます。

```toml
[package]
name = "my_app"
version = "0.1.0"
edition = "2026"

[dependencies]
akashi = { path = "../akashi" }
```

リポジトリ自体のテストを動かして環境を確認する場合は、Akashi のルートディレクトリで次を実行します。

```sh
shiki test
```

## 最初のプロパティテスト

「配列を 2 回反転すると元の配列に戻る」という性質を、`@test` 関数の中で `akashi.check` を使って検査する最小例です。

```shiki
import akashi as a

@test fn double_reverse() {
  let config = a.Config { seed: 7, trials: 100, .. }
  let result = a.check(a.arrays(), config, fn(xs: Array[Int]) {
    if xs.reverse().reverse() == xs {
      a.Pass
    } else {
      a.Fail("reverse", "order changed")
    }
  }).unwrap()
  assert result.stop == a.Passed
}
```

### 各要素の役割

1. **生成器 `a.arrays()`**：長さ `0`〜`size`、要素 `-size`〜`size` の整数配列を生成し、失敗時には縮小候補も提供する `Strategy[Array[Int]]` です。
2. **設定 `a.Config`**：`seed` を必ず指定します。省略したフィールドには既定値が入ります（`trials = 100`、`size = 16`、`discards = 100`、`budget = 500`）。
3. **判定関数 `fn(T) -> a.Verdict`**：純粋な判定関数を渡します。戻り値は次の 3 通りです。
   - `a.Pass`：性質を満たした。
   - `a.Discard`：前提条件を満たさない入力なので試行対象から除外する。
   - `a.Fail(kind, detail)`：性質に反した。第 1 引数の `kind` が失敗分類（縮小時に一致を保つ識別子）、第 2 引数の `detail` が詳細メッセージです。
4. **結果の検証**：`check` の戻り値は `Result[Report[T], String]` です。`Config` に不正な値があるときだけ `Err` になります。テスト自体の合否は必ず `Report.stop` で確認してください。成功と言えるのは **`a.Passed` だけ** です。

## `std.test`・`@test` と組み合わせる

既存の Shiki テストランナー（`shiki test`）に組み込む際は、`result.stop == a.Passed` を検証し、失敗時に `a.message(result)` を出力すると原因の特定が容易になります。

```shiki
import akashi as a
import std.test

fn dedup_buggy(xs: Array[Int]) -> Array[Int] {
  let mut unique: Array[Int] = []
  for x in xs {
    if !unique.contains(x) { unique = unique.push(x) }
  }
  unique
}

@test fn preserve_length() {
  let config = a.Config { seed: 7, trials: 100, .. }
  let report = a.check(a.arrays(), config, fn(xs: Array[Int]) {
    if dedup_buggy(xs).len() == xs.len() {
      a.Pass
    } else {
      a.Fail("length", "duplicate lost")
    }
  }).unwrap()

  if report.stop != a.Passed {
    // 失敗理由・停止理由・生成器版名・seed・試行番号・縮小回数を 1 行で表示
    test.fail(a.message(report))
  }
}
```

`a.message(report)` は次のような文字列を返します。

```text
length: duplicate lost (exhausted) array/1 seed=7 trial=3 shrinks=12
```

縮小後の最小反例そのものを取り出したいときは `report.minimal`（`Option[T]`）を参照します。この例では重複要素を含む配列が自動で `[0, 0]` まで縮みます。

## `Config` の制約と検証

`check`・`check_async`・`examples`・`regression`・`replay` は実行前に `Config` を検証し、次の条件を満たさない場合は `Err` を返します。

| フィールド | 型 | 既定値 | 有効範囲 | 説明 |
| --- | --- | --- | --- | --- |
| `seed` | `Int` | （必須） | 任意 | 乱数生成器 `std.random.rng(seed)` の初期シード |
| `trials` | `Int` | `100` | `> 0` | `Discard` を除いた有効な試行回数 |
| `size` | `Int` | `16` | `0..=128` | `integers()` や `arrays()` などが参照するサイズ上限 |
| `discards` | `Int` | `100` | `>= 0` | 許容する `Discard` 回数の上限（これを超えると `TooManyDiscards`） |
| `budget` | `Int` | `500` | `>= 0` | 縮小時の判定関数呼び出し回数の上限 |

## 応用的なテスト実行

Akashi は同期の `check` に加え、次のテスト形式も標準で提供しています。

- **非同期テスト（`check_async`）**：`async fn(T) -> Verdict effects { Async | e }` を受け取り、直列に実行・縮小します。失敗時は再評価と縮小で同じ処理が繰り返されるため、入力ごとに状態を初期化してください。
- **状態遷移テスト（`stateful`）**：操作列 `Strategy[Array[A]]` を生成し、初期状態 `initial: M` から `step` で状態を進めながら毎ステップ後に不変条件 `invariant_fn` を検証します。縮小候補ごとに初期状態から再実行されます。
- **生成分布とカバレッジ確認（`examples` / `distribution` / `coverage`）**：実際に生成されたサンプルの傾向を集計し、特定の分類が期待以上の割合で含まれているかを確認できます。
- **回帰ケース管理（`save` / `load` / `regression`）**：縮小した反例を JSON に保存し、次回以降は保存済みケースを優先して再検証できます。

## 付属サンプルを実行する

リポジトリには 2 つの実行可能なサンプルが同梱されています。

### 1. HTTP パスのエンコードとルート照合（`examples/routes`）

空文字・日本語・空白・`/`・`%` を含むパスセグメントを生成し、`std.http.path_params` の性質検査と、誤ったデコード実装の縮小経路を確認します。

```sh
shiki run examples/routes
```

### 2. 反例の保存と回帰テスト（`examples/regression`）

反例を `example.json` と `cases.json` に保存し、2 回目の実行では保存済みケースが先に検証される様子を確認します。ファイルへの書き込みと更新のため `policy.json` を指定します。

```sh
cd examples/regression
shiki run --policy policy.json
shiki run --policy policy.json
```

## 次に読むページ

- [生成器と合成](../generators/)：すべての組み込み生成器、`map` / `flat_map` / `filter` / `recursive`、独自型 `Strategy` の作成方法
- [縮小・再現・回帰テスト](../shrinking-and-replay/)：反例縮小の仕組み、停止理由、シード再現、JSON 回帰テストの運用
- [API リファレンス](../../reference/api/)：公開されている全型・全関数の詳細仕様
