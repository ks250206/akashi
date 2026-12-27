# 公開 API

`python tools/quality.py --update` で生成します。変更時は差分と互換性を確認してください。

## akashi

~~~shiki
pub async fn check_async[T](s: Strategy[T], c: Config, prop: async fn(T) -> Verdict effects { Async | e }) -> Result[Report[T], String] effects { Async | e }
pub async fn database[T: Codec](dir: String, name: String, s: Strategy[T], c: Config, prop: fn(T) -> Verdict) -> Result[Report[T], String] effects { Async, FileSystem }
pub async fn load[T: Codec](path: String) -> Result[T, String] effects { Async, FileSystem }
pub async fn regression[T: Codec](path: String, s: Strategy[T], c: Config, prop: fn(T) -> Verdict) -> Result[Report[T], String] effects { Async, FileSystem }
pub async fn save[T: Codec](path: String, value: T) -> Result[Unit, String] effects { Async, FileSystem }
pub enum Stop { Passed, TooManyDiscards, Unstable, Exhausted, Budget }
pub enum Verdict { Pass, Discard, Fail(String, String) }
pub fn array_of[T](s: Strategy[T], minimum: Int, maximum: Int) -> Result[Strategy[Array[T]], String]
pub fn arrays() -> Strategy[Array[Int]]
pub fn assertion[T: Codec](name: String, r: Report[T]) -> Result[Unit, String]
pub fn booleans() -> Strategy[Bool]
pub fn boundary_ints(low: Int, high: Int) -> Result[Strategy[Int], String]
pub fn check[T](s: Strategy[T], c: Config, prop: fn(T) -> Verdict) -> Result[Report[T], String]
pub fn check_cases[T](cases: Array[T], s: Strategy[T], c: Config, prop: fn(T) -> Verdict) -> Result[Report[T], String]
pub fn context[T](operation: String, result: Result[T, String]) -> Result[T, Failure]
pub fn coverage(counts: Map[String, Int], name: String, minimum: F64) -> Result[Unit, String]
pub fn datetimes() -> Strategy[String]
pub fn dictionaries[K: Eq + Hash, V](keys: Strategy[K], values: Strategy[V], max_size: Int) -> Result[Strategy[Map[K, V]], String]
pub fn distribution[T](s: Strategy[T], c: Config, classify: fn(T) -> String) -> Result[Map[String, Int], String]
pub fn examples[T](s: Strategy[T], c: Config) -> Result[Array[T], String]
pub fn filter[T](s: Strategy[T], version: String, predicate: fn(T) -> Bool) -> Strategy[T]
pub fn flat_map[A, B](s: Strategy[A], version: String, f: fn(A) -> Strategy[B]) -> Strategy[B]
pub fn float_edges() -> Strategy[F64]
pub fn floats(low: F64, high: F64) -> Result[Strategy[F64], String]
pub fn floats32(low: F64, high: F64) -> Result[Strategy[F32], String]
pub fn for_all[T: Codec](name: String, s: Strategy[T], c: Config, prop: fn(T) -> Verdict) -> Result[Unit, String]
pub fn frequency[T](weights: Array[F64], choices: Array[Strategy[T]]) -> Result[Strategy[T], String]
pub fn int_range(low: Int, high: Int) -> Result[Strategy[Int], String]
pub fn integers() -> Strategy[Int]
pub fn json_documents() -> Strategy[String]
pub fn just[T](value: T, version: String) -> Strategy[T]
pub fn map[A, B](s: Strategy[A], version: String, f: fn(A) -> B) -> Strategy[B]
pub fn message[T](r: Report[T]) -> String
pub fn one_of[T](choices: Array[Strategy[T]]) -> Result[Strategy[T], String]
pub fn optional[T](s: Strategy[T]) -> Strategy[Option[T]]
pub fn pair[A, B](a: Strategy[A], b: Strategy[B]) -> Strategy[(A, B)]
pub fn paths() -> Strategy[String]
pub fn record[A, B, T](a: Strategy[A], b: Strategy[B], version: String, build: fn(A, B) -> T) -> Strategy[T]
pub fn recursive[T](base: Strategy[T], depth: Int, extend: fn(Strategy[T]) -> Strategy[T]) -> Result[Strategy[T], String]
pub fn replay[T](s: Strategy[T], report: Report[T]) -> Result[T, String]
pub fn results[A, B](a: Strategy[A], b: Strategy[B]) -> Strategy[Result[A, B]]
pub fn sampled_from[T](xs: Array[T], version: String) -> Result[Strategy[T], String]
pub fn sets[T: Eq + Hash](s: Strategy[T], max_size: Int) -> Result[Strategy[Set[T]], String]
pub fn simplify(xs: Array[Int]) -> Array[Array[Int]]
pub fn smaller(x: Int) -> Array[Int]
pub fn stateful[M, A](actions: Strategy[Array[A]], c: Config, initial: M, step: fn(M, A) -> Result[M, Verdict], invariant_fn: fn(M) -> Verdict) -> Result[Report[Array[A]], String]
pub fn strategy[T](version: String, generate: fn(random.Rng, Int) -> (T, random.Rng), shrink: fn(T) -> Array[T]) -> Strategy[T]
pub fn string(minimum: Int, maximum: Int) -> Result[Strategy[String], String]
pub fn such_that[T](s: Strategy[T], version: String, predicate: fn(T) -> Bool) -> Strategy[T]
pub fn text_from(alphabet: String, minimum: Int, maximum: Int) -> Result[Strategy[String], String]
pub fn variant[A, T](source: Strategy[A], version: String, build: fn(A) -> T) -> Strategy[T]
pub struct Config { pub seed: Int, pub trials: Int = 100, pub size: Int = 16, pub discards: Int = 100, pub budget: Int = 500, }
pub struct Failure { pub library: String, pub operation: String, pub detail: String }
pub struct Report[T] { pub config: Config, pub version: String, pub trial: Int, pub discarded: Int, pub original: Option[T], pub minimal: Option[T], pub verdict: Verdict, pub path: Array[T], pub evaluations: Int, pub stop: Stop, }
pub struct Strategy[T] { pub version: String, /* private fields */ }
~~~
