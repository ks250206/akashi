# akashi（証）

Reproducible property-based testing and counterexample shrinking for Shiki.

性質を満たさない入力を探し、失敗を再現できる小さな例に絞ります。最初の対象は整数、配列、タプルと、それらを組み合わせたユーザー定義型です。

## 使い方

[Shiki 0.13.0 開発版（51c83cb）](https://github.com/ks250206/shiki-lang/tree/51c83cb45101867aadb9c1361a2b77a87b8ce948) の Linux Interpreter で確認しています。CLI を PATH に置き、このリポジトリで `shiki test` を実行してください。利用側のプロジェクトからは `shiki add akashi --path ../akashi` で追加できます。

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

## 0.2 の生成器と合成

| 操作 | 挙動 |
|---|---|
| booleans, int_range, floats, floats32 | 数値範囲は下限を含み上限を含みません。float_edges は ±0、有限の極値、無限大、NaN を含みます |
| string, text_from | 最短・最長の文字数を指定します。text_from は指定した文字集合から選びます |
| array_of, sets, dictionaries | 任意型の配列、集合、辞書を生成します。集合・辞書の上限は重複を除く前の要素数です。辞書は同じキーの最後の値を採用します |
| pair, optional, results | タプル、Option、Result を生成します |
| just, sampled_from, one_of, frequency | 定数、候補値、戦略の選択、重み付き選択に対応します |
| map, flat_map, filter, such_that | 値の変換、入力に依存する戦略、条件による絞り込みを行います |
| recursive | 指定した深さまで戦略を拡張します。各段階で基底戦略も選べます |

型変換でも元の縮小候補をたどれます。flat_map は外側の入力を固定して内側を縮小します。変換関数と定数には再現時の識別用に版名を渡してください。実行可能な組合せは [generators.shiki](tests/generators.shiki) を参照してください。

~~~shiki
let names = a.string(1, 20).unwrap()
let ages = a.int_range(0, 121).unwrap()
let users = a.pair(names, ages)
let config = a.Config { seed: 42, trials: 50, .. }
let inputs = a.examples(users, config).unwrap()
~~~

## 0.2 のテスト実行

- examples は有効な値だけを返します。distribution は分類ごとの件数を集計し、coverage は最小割合を 0〜1 で検査します。
- stateful は操作列の候補ごとに初期状態から再開します。step の Err(Discard) で前提条件外の列を除きます。各操作直後に不変条件を検査します。
- check_async は非同期の判定関数を直列実行します。失敗時には再評価と縮小で同じ処理が繰り返されるため、入力ごとに状態を初期化してください。
- regression は保存済みの具体値を先に判定し、失敗がなければ通常の生成に進みます。新しい安定した反例だけを JSON 配列に追記します。既存ファイルを更新するには modify 権限が必要です。1ファイルを複数プロセスで同時に更新しないでください。
- [回帰例](examples/regression/src/main.shiki) は example.json と cases.json を作成します。Linux 上で Interpreter と Native を確認しました。

### 縮小と再現性

- frequency と one_of は重みが正の先行候補を先に試します。recursive は各階層を一度だけ版名に含めます。枝の順番を単純なものから並べてください。
- arrays は同じ整数を一括で縮小します。array_of は要素の等価性を仮定せず、区間削除と各要素の縮小を行います。
- stateful は初期状態も検査します。Err(Pass) は状態を変えずに次の操作に進みます。候補を調べ尽くした場合は予算の最終回でも Exhausted になります。
- 保存済みケースで失敗すると1回再確認します。再現しない場合は Unstable です。保存済みの値は Report.original から取得できます。例ではファイルの追記用に modify も許可しています。

## プロパティテストを追加する

テスト名と同じ識別子を渡し、テスト関数から結果を直接返すと、失敗時に seed、縮小後の反例、再実行コマンドが表示されます。再実行には同じ生成器と設定を使います。

~~~shiki
import akashi as a

@test fn bounds() -> Result[Unit, String] {
  let values = a.boundary_ints(-100, 101)?
  a.for_all("bounds", values, a.Config { seed: 42, .. }, fn(n: Int) {
    if n >= -100 && n <= 100 { a.Pass } else { a.Fail("range", "outside") }
  })
}
~~~

- `record` は2つの生成器の値をコンストラクターに渡します。さらに組み合わせれば3フィールド以上も扱えます。`variant` と `one_of` で列挙型を作れます。[生成例](tests/property.shiki)
- `boundary_ints(low, high)` は半開区間の両端と区間内の −1、0、1 に重みを付けます。必ず先に試す値は `check_cases` に配列で渡します。指定例の失敗時は具体値を保持し、生成した値は通常どおり縮小します。
- `datetimes` は1970年から2099年の UTC 日時、`paths` は相対パス、`json_documents` は整数配列、オブジェクト、基本値の JSON テキストを生成します。
- `database(dir, name, strategy, config, prop)` はディレクトリを作り、テストごとに `case-名前.json` を管理します。ASCII 英数字と下線の識別子を使い、同名のテストを同時に書き込まないでください。権限は [regression](examples/regression) の例を参照してください。
- `python tools/properties.py --jobs 2 --timeout-ms 30000 bounded generated_records` は重複しないテスト名のフィルターを別プロセスで並列実行します。制限時間は各テストに適用します。seed はテスト内で固定し、結果は指定順に `target/properties/junit.xml` と `index.html` に保存します。引数を省くと全テストを一度実行します。

## API と互換性

[公開 API 一覧](API.md) と [変更履歴](CHANGELOG.md) を参照してください。既存の Result 戻り値を保ち、必要な箇所で `context("load", result)` を使うと、ライブラリ名、操作名、元のエラーを持つ Failure に変換できます。

`shiki test` でテストを実行します。`python tools/quality.py` は API 一覧と実装の一致を検査し、[性能測定用の例](examples/performance/src/main.shiki) を Interpreter で測定します。中央値が設定した上限を超えると失敗します。実行環境の差を考慮した粗い検査です。公開 API の変更時は互換性と移行方法を確認して変更履歴に記載し、`python tools/quality.py --update` で一覧を更新します。将来廃止する API は削除前に代替手段を案内します。
