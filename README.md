# akashi（証）

Reproducible property-based testing and counterexample shrinking for Shiki.

性質を満たさない入力を探し、失敗を再現できる小さな例に絞ります。最初の対象は整数、配列、タプルと、それらを組み合わせたユーザー定義型です。

## 使い方

[Shiki 0.10.0（28ed34b）](https://github.com/ks250206/shiki-lang/tree/28ed34bf66755b93d4086dff5d32be8eec4098b1) の Linux Interpreter で確認しています。CLI を PATH に置き、このリポジトリで `shiki test` を実行してください。利用側のプロジェクトからは `shiki add akashi --path ../akashi` で追加できます。

```shiki
import akashi as a

@test fn double_reverse() {
  let config = a.Config { seed: 7, trials: 100, .. }
  let result = a.check(a.arrays(), config, fn(xs: Array[Int]) {
    if xs.reverse().reverse() == xs { a.Pass } else { a.Fail("reverse", "order changed") }
  }).unwrap()
  assert result.stop == a.Passed
}
```

## 反例を調べる

`check` は純粋な判定関数を受け取ります。設定エラーは Err です。テスト結果は Report の stop で判別してください。成功は Passed だけです。

| 停止理由 | 意味 |
|---|---|
| TooManyDiscards | 条件外や Discard が上限を超えた |
| Unstable | 最初の失敗を再評価すると結果が変わった |
| Exhausted | 同じ失敗分類を保つ縮小候補が尽きた |
| Budget | 縮小判定の予算を使い切った |

`original` と `minimal` は元の反例と縮小後の値、`path` は採用した経路です。大域的な最小性は保証しません。`message(report)` で失敗理由、seed、試行番号、縮小回数を表示できます。`replay(strategy,report)` は元の入力を再生成します。生成手順や条件を変えたら版名も変更してください。

```sh
cd examples/regression
shiki run --policy policy.json
shiki run --policy policy.json
```

初回は長さが変わる反例を探し、縮小した `[0,0]` を example.json に保存します。次回は保存した具体値を読みます。`save / load` の対象は JSON に変換できる Codec 型です。

## 生成器

`integers()` は −size から size、`arrays()` は長さ0から size の整数配列を生成します。size は0〜128、既定は16です。`pair`、`optional` で合成でき、`filter` の条件は縮小にも適用します。`strategy(version,generate,shrink)` で独自型を扱えます。generate は乱数状態と size から値と次の状態を、shrink は単純な候補の配列を返します。予算は判定回数に適用し、候補の構築コストは含みません。

[設計書](DESIGN.md) · [列挙型の例とテスト](tests/core.shiki)
