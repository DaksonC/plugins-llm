# Patterns: Node/Java habit → Go

Each entry: the habit, why it breaks in Go, and the fix.

## Concept map

| Node.js / TypeScript | Java | Go |
| --- | --- | --- |
| `throw` / `try…catch` | exceptions | return `error`; check `if err != nil` |
| `Promise.all` | `CompletableFuture.allOf` | `errgroup.Group` (`golang.org/x/sync/errgroup`) |
| `async/await` | threads / executors | goroutines + channels, with `context.Context` |
| `AbortController` | `Future.cancel`, interrupts | `context.WithCancel` / `WithTimeout` |
| class | class | struct + methods; functions when there is no state |
| `implements` | `implements` | implicit interfaces, declared where they are *used* |
| inheritance | `extends` | composition; embedding only to promote behavior |
| DI container / NestJS modules | Spring | constructors: `NewService(repo Repo, log *slog.Logger)` |
| middleware / decorators | annotations, AOP | explicit wrappers: `func(http.Handler) http.Handler` |
| `undefined` / `null` | `null`, `Optional` | zero values; pointers or `ok` bools when "absent" matters |
| `number` | `int`, `long`, `double` | pick the type: `int64`, `float64`; money in integer cents |
| `console.log` / winston | SLF4J | `log/slog` |
| Jest | JUnit | `testing` with table-driven tests and `t.Run` |

## Errors

**Ignoring errors**
```go
data, _ := os.ReadFile(path) // habit: "it won't fail"
```
Silent failures. Fix: handle or return with context.
```go
data, err := os.ReadFile(path)
if err != nil {
	return fmt.Errorf("read config %s: %w", path, err)
}
```

**`panic` as `throw`** — panics crash the program unless recovered and are for programmer bugs, not expected failures. Return errors.

**Comparing error strings**
```go
if err.Error() == "not found" { … }
```
Breaks when anyone adds context. Fix: sentinel or typed errors with `errors.Is` / `errors.As`, and wrap with `%w` (not `%v`) so they stay inspectable.

**Log and return** — logging the error and returning it produces duplicate logs at every layer. Either handle it (log) or return it with context; log once at the edge.

## Nil interfaces

```go
func find() error {
	var e *MyErr = nil
	return e // returns a non-nil error interface holding a nil pointer
}
if err := find(); err != nil { /* always true */ }
```
An interface is nil only when both type and value are nil. Fix: `return nil` explicitly.

## Goroutines and concurrency

**Fire-and-forget goroutines** (like an un-awaited promise) leak when they block forever on a channel nobody reads. Every goroutine needs a way to finish: a `ctx.Done()` case, a closed channel, or a `WaitGroup`/`errgroup` owner.

**Parallel calls like `Promise.all`**
```go
g, ctx := errgroup.WithContext(ctx)
var user User
var orders []Order
g.Go(func() (err error) { user, err = users.Get(ctx, id); return })
g.Go(func() (err error) { orders, err = orderRepo.List(ctx, id); return })
if err := g.Wait(); err != nil {
	return err
}
```
The first error cancels the rest through `ctx`. Use `g.SetLimit(n)` to bound concurrency.

**Maps are not thread-safe** — concurrent writes crash with `fatal error: concurrent map writes`. Use a `sync.Mutex`, `sync.Map` for specific cases, or keep the map owned by one goroutine. Run `go test -race`.

**Writing to a nil map panics**: `var m map[string]int; m["a"] = 1`. Initialize with `make`.

**Channels** — the sender closes, never the receiver; closing twice panics; sending on a closed channel panics. Don't use channels where a mutex is simpler.

**Loop variables** — before Go 1.22, goroutines and closures in a `for` loop captured the same variable. Check `go.mod`; on older versions copy it (`v := v`).

**Copying a struct with a mutex** — passing a struct containing `sync.Mutex` by value copies the lock. Use pointer receivers; `go vet` flags this (copylocks).

## Context and I/O

**No context** — Java/Node code often has no cancellation. In Go, functions that do I/O take `ctx context.Context` as the first parameter and pass it down (`db.QueryContext`, `http.NewRequestWithContext`). Never store it in a struct.

**HTTP client without timeout** — `http.DefaultClient` and `&http.Client{}` have **no timeout**; a slow server hangs the goroutine forever.
```go
client := &http.Client{Timeout: 10 * time.Second}
```

**Unclosed bodies and rows** — leak connections until the pool is exhausted.
```go
resp, err := client.Do(req)
if err != nil { return err }
defer resp.Body.Close()
```
Same for `rows.Close()` and checking `rows.Err()` after the loop.

**`defer` inside a loop** runs at function end, not iteration end: files/rows stay open for the whole loop. Move the body into a function.

## Data semantics

**Slices share memory**
```go
a := make([]int, 3, 10)
b := append(a, 4) // b shares a's backing array
a = append(a, 99) // overwrites b[3]
```
When you need an independent copy: `slices.Clone` (1.21+) or `append([]T(nil), s...)`.

**Value vs pointer receivers** — a value receiver modifies a copy (like passing a struct by value in Java would surprise you). Mutating methods need pointer receivers; keep receivers consistent per type.

**JSON zero values** — unlike JS `undefined`, a missing field decodes to the zero value: you can't tell "absent" from `0`/`""`/`false`. Use pointers (`*int`) when absence matters. `omitempty` drops zero values on output, which may hide a legitimate `0`.

**Money as float** — use integer cents (`int64`) or a decimal library, as in Java's `BigDecimal`.

## Design

**Interfaces everywhere (Java habit)** — in Go, accept interfaces, return structs. Declare a small interface in the package that *consumes* it, with only the methods it needs. Don't create `UserServiceInterface` next to `UserService`.

**Getters and setters** — exported fields are fine for plain data. If a getter is needed, name it `Owner()`, not `GetOwner()`.

**Layer packages** (`controllers`, `services`, `repositories`, `utils`) — organize by feature/domain; avoid `utils`, `common`, `helpers`.

**Embedding as inheritance** — embedding promotes methods; it is not polymorphism, and the embedded type doesn't know about the outer type. Prefer explicit fields unless promotion is the point.

**Frameworks by default** — Express/Spring habits lead to heavy frameworks. Go 1.22+ `net/http` handles method and path patterns (`mux.HandleFunc("GET /users/{id}", h)`); add a router or framework when it removes real code.

**Generics for everything** — use generics for containers and algorithms; prefer concrete types or small interfaces for business logic.

## Style that matters

- Initialisms keep case: `userID`, `HTTPServer`, `parseURL`.
- Error strings: lowercase, no final punctuation (`"open config: %w"`).
- Short receiver names (`func (s *Store)`), not `this`/`self`.
- Early return; avoid `else` after `return`.
- Package names: short, lowercase, no underscores; don't repeat the package in names (`order.Order` is fine, `order.OrderService` stutters).

## Tests

Table-driven with subtests:
```go
tests := []struct {
	name string
	in   string
	want int
}{
	{"empty", "", 0},
	{"one word", "go", 1},
}
for _, tt := range tests {
	t.Run(tt.name, func(t *testing.T) {
		if got := Count(tt.in); got != tt.want {
			t.Errorf("Count(%q) = %d, want %d", tt.in, got, tt.want)
		}
	})
}
```
Always run with `-race` in CI. Use `httptest` for handlers and clients instead of mocking `net/http`.
