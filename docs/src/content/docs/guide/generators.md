---
title: 生成器と合成
description: 組み込みジェネレーターの使い方、map / flat_map / filter / recursive による合成、カスタム型 Strategy の作成、生成分布の検証。
---

Akashi では、入力の生成方法と縮小方法をひとまとめにした型を **`Strategy[T]`** と呼びます。すべての `Strategy[T]` は公開フィールド `version: String` を持ち、再現時（`replay`）に生成器の整合性を確認するために使われます。

## 組み込み生成器の一覧

### 数値・真偽値

| 関数 | 戻り値 | 生成範囲と挙動 |
| --- | --- | --- |
| `booleans()` | `Strategy[Bool]` | `true` / `false` を均等に生成。`true` は `false` へ縮小 |
| `integers()` | `Strategy[Int]` | `Config.size` に応じて `-size..=size` の整数を生成 |
| `int_range(low, high)` | `Result[Strategy[Int], String]` | 半開区間 `[low, high)` の整数を生成。`low >= high` は `Err` |
| `floats(low, high)` | `Result[Strategy[F64], String]` | 有限な半開区間 `[low, high)` の `F64` を生成 |
| `floats32(low, high)` | `Result[Strategy[F32], String]` | `F32` 表現可能範囲内の半開区間 `[low, high)` の `F32` を生成 |
| `float_edges()` | `Strategy[F64]` | `±0.0`・`±1.0`・`±F64.MAX`・`±Infinity`・`NaN` の境界値を選択 |

:::note
`int_range`・`floats`・`floats32` はいずれも **下限を含み、上限を含まない半開区間 `[low, high)`** です。また `floats32` は指定区間内に表現可能な `F32` 値が 1 つも存在しない場合（例：`floats32(1.00000001, 1.00000002)`）に `Err("no F32 in interval")` を返します。
:::

### 文字列

| 関数 | 戻り値 | 生成範囲と挙動 |
| --- | --- | --- |
| `string(min, max)` | `Result[Strategy[String], String]` | 文字数 `min..=max`（両端含む）の文字列を生成。ASCII・空白・記号・日本語（`あ漢字`）・アクセント記号・絵文字（`🙂`）・結合文字（`\u{301}`）・改行・タブを含む文字集合を使用 |
| `text_from(alphabet, min, max)` | `Result[Strategy[String], String]` | `alphabet` に含まれる文字（`Char`）から文字数 `min..=max` の文字列を生成。空文字列の `alphabet` は `Err` |

`text_from` は先頭にある文字ほど単純な候補として縮小します。縮小後に分かりやすい文字（例：`"a"` や `"/"`）を `alphabet` の先頭側に並べると、見やすい最小反例が得られます。

### 配列・集合・辞書・複合型

| 関数 | 戻り値 | 生成範囲と挙動 |
| --- | --- | --- |
| `arrays()` | `Strategy[Array[Int]]` | 長さ `0..=size` の整数配列。区間削除・要素縮小に加え、**同じ整数の一括縮小**に対応 |
| `array_of(s, min, max)` | `Result[Strategy[Array[T]], String]` | 任意型 `T` の長さ `min..=max` の配列（`0 <= min <= max <= 65536`）。要素の等価性を仮定せず、区間削除と要素縮小を実施 |
| `sets(s, max_size)` | `Result[Strategy[Set[T]], String]` | `T: Eq + Hash` の集合を生成。`max_size` は重複除去 **前** の要素数上限 |
| `dictionaries(keys, values, max_size)` | `Result[Strategy[Map[K, V]], String]` | `K: Eq + Hash` の辞書を生成。`max_size` は重複除去前の件数上限で、同一キーは後から挿入した値を採用 |
| `pair(a, b)` | `Strategy[(A, B)]` | 2 要素タプルを生成。第 1 要素、第 2 要素の順に縮小 |
| `optional(s)` | `Strategy[Option[T]]` | `None` と `Some(x)` を均等に生成。`Some(x)` はまず `None` への縮小を試みる |
| `results(a, b)` | `Strategy[Result[A, B]]` | `Ok(x)` と `Err(y)` を均等に生成。`Ok` が先行枝のため、`Err` から `Ok` への縮小も試みる |

```shiki
import akashi as a

let names = a.string(1, 20).unwrap()
let ages = a.int_range(0, 121).unwrap()
let users = a.pair(names, ages)
let config = a.Config { seed: 42, trials: 50, .. }
let inputs = a.examples(users, config).unwrap()
```

### 定数と分岐選択

| 関数 | 戻り値 | 挙動 |
| --- | --- | --- |
| `just(value, version)` | `Strategy[T]` | 乱数を消費せず常に `value` を返す定数戦略（縮小候補なし） |
| `sampled_from(xs, version)` | `Result[Strategy[T], String]` | 空でない配列 `xs` から均等に選択。インデックス `0` 側へ縮小 |
| `one_of(choices)` | `Result[Strategy[T], String]` | 戦略の配列 `choices` から均等に選択。配列の前方にある戦略を単純な候補として優先縮小 |
| `frequency(weights, choices)` | `Result[Strategy[T], String]` | 重み `weights: Array[F64]` に従って戦略を選択。縮小時は重みが正（`> 0.0`）の先行候補を優先 |

`one_of` や `frequency` に渡す候補は、**単純な戦略から複雑な戦略の順に並べる** と縮小が効果的に働きます。たとえば `frequency([0.0, 1.0, 1000000.0], [off, a, b])` のように重み `0.0` の枝は縮小候補としてもスキップされます。

## 合成・変換・絞り込み・再帰

Akashi のコンビネータは、生成時だけでなく **縮小木（`Sample[T]` の遅延構造）も一貫して引き継ぐ** ように設計されています。

### `map`：型変換しても縮小候補を失わない

```shiki
let evens = a.map(a.int_range(3, 10).unwrap(), "double", fn(i: Int) { i * 2 })
let arr = a.array_of(evens, 1, 5).unwrap()
```

`map(s, version, f)` は変換関数 `f` が逆関数を持たない場合でも、変換前の戦略 `s` の縮小候補をたどって各候補に `f` を適用します。そのため、上の例では常に `6`（`3 * 2`）や `[6]` に向かって自然に縮小します。

### `filter` / `such_that`：条件による絞り込み

```shiki
let nonzero = a.filter(a.integers(), "nonzero", fn(x: Int) { x != 0 })
let quotients = a.map(nonzero, "divide", fn(x: Int) { 100 / x })
```

`filter`（別名 `such_that`）で指定した述語 `predicate` は、**生成時と縮小時の両方に適用** されます。さらに、条件で拒否された値は後続の `map` や `flat_map` に一切渡されないため、上の例で `100 / 0` が評価されることはありません。

:::caution
条件が厳しすぎて生成値が頻繁に棄却されると、試行が `Config.discards` の上限を超えて `Stop.TooManyDiscards` で停止します。狭い範囲や構造的制約は `filter` で弾くよりも、`int_range`・`map`・`flat_map` で最初から有効な値だけを生成する構成にしてください。
:::

### `flat_map`：入力に依存する戦略

```shiki
let even_len = a.map(a.int_range(1, 5).unwrap(), "double", fn(i: Int) { i * 2 })
let flags = a.flat_map(even_len, "length", fn(n: Int) {
  a.array_of(a.booleans(), n, n).unwrap()
})
```

`flat_map(s, version, f)` は外側の戦略 `s` で生成した値を使って内側の戦略 `f(a)` を組み立てます。縮小時は **外側の入力を固定したまま内側を縮小** します。

### `recursive`：木構造などの再帰データ

```shiki
let tree = a.recursive(a.just(0, "leaf"), 4, fn(sub: a.Strategy[Int]) {
  a.map(a.pair(sub, sub), "node", fn(x: (Int, Int)) { 1 + x.0 + x.1 })
}).unwrap()
```

`recursive(base, depth, extend)` は `base` を基底に最大 `depth`（`0..=16`）段階まで戦略を拡張します。各段階で `one_of([base, extend(prev)])` を作るため、どの深さからでも `base` 側へ縮小できます。また、再帰参照が `extend` 内で複数回使われても、各階層の定義は版名に 1 度だけ記録されるため、深さ `16` でも `version` 文字列が爆発しません。

:::tip
`map`・`flat_map`・`filter`・`such_that`・`just`・`sampled_from`・`strategy` には **版名（`version: String`）** を渡します。変換ロジックや条件を変更したときは版名も更新することで、古い `Report` を誤って `replay` してしまう事故を防げます。
:::

## 独自型の生成器を作る

構造体や列挙型は、`pair`・`map`・`one_of` の組み合わせで作るのが最も手軽です。縮小順序を細かく制御したい場合や、乱数から直接生成したい場合は `strategy(version, generate, shrink)` を使います。

```shiki
import akashi as a
import std.random

enum Operation { Put(Int), Reset }

fn op_strategy() -> a.Strategy[Operation] {
  a.strategy(
    "op/1",
    fn(r: random.Rng, _size: Int) {
      let (x, next) = r.next_int(2, 9).unwrap()
      (Put(x), next)
    },
    fn(op: Operation) {
      match op {
        Reset => [],
        Put(x) => if x == 0 { [Reset] } else { [Reset, Put(0)] },
      }
    },
  )
}
```

- `generate: fn(random.Rng, Int) -> (T, random.Rng)`：乱数状態と `Config.size` を受け取り、生成値と次の乱数状態を返します。
- `shrink: fn(T) -> Array[T]`：現在の値より単純な候補の配列を、優先的に試したい順で返します。整数や整数配列を内包する独自型では、公開ヘルパーの `a.smaller` や `a.simplify` をそのまま流用できます。

## 実践例：URL エンコード後のパスを安全に縮小する

文字列を直接生成してからパーセントエンコード済みのパスとして扱うと、縮小の途中で `%2F` が `%2` のように壊れて無効な入力になりがちです。`examples/routes/src/main.shiki` のように、**デコード済みの構造（セグメント配列）を生成してからエンコードする** と、縮小候補が常に妥当な URL パスになります。

```shiki
import akashi as a
import std.url

// デコード済みセグメントを生成すれば、縮小中に %HH が途中で切れない
fn segments() -> a.Strategy[Array[String]] {
  let part = a.text_from("a/桜 +%?会", 0, 5).unwrap()
  a.array_of(part, 1, 6).unwrap()
}

fn encode_path(parts: Array[String]) -> String {
  let mut encoded: Array[String] = []
  for part in parts {
    encoded = encoded.push(url.encode(part).unwrap())
  }
  "/" + encoded.join("/")
}
```

## 生成結果と偏りを検査する

意図した入力が十分に生成されているかを確認するには、`examples`・`distribution`・`coverage` を使います。

```shiki
import akashi as a

@test fn check_distribution() {
  let config = a.Config { seed: 13, trials: 40, .. }
  let counts = a.distribution(a.booleans(), config, fn(b: Bool) {
    if b { "yes" } else { "no" }
  }).unwrap()
  assert a.coverage(counts, "yes", 0.1).is_ok()
  assert a.coverage(counts, "no", 0.1).is_ok()
}
```

- `examples(s, config)`：フィルタを通過した有効な値だけを `config.trials` 件集めて返します。
- `distribution(s, config, classify)`：`examples` で得た値をラベルごとに集計し、`Map[String, Int]` を返します。
- `coverage(counts, name, minimum)`：全体件数に対する `name` の割合が `minimum`（`0.0`〜`1.0`）以上であることを検証します。不足している場合は `Err("insufficient coverage: " + name)` を返します。

## 次に読むページ

- [縮小・再現・回帰テスト](../shrinking-and-replay/)：自動縮小のアルゴリズム、停止理由、シード再現、JSON 回帰ケースの運用
- [API リファレンス](../../reference/api/)：全生成器・コンビネータの正確なシグネチャとエラー条件
