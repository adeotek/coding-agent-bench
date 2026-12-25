`/app/pipeline` is a small .NET 11 solution:

- `src/Pipeline.Core` — abstractions (`IBatchSource`, `IEnricher`, `IBatchWriter`, `BatchItem`,
  `EnrichedItem`) and `BatchImporter` (`ImportAsync(CancellationToken cancellationToken = default)`).
- `tests/Pipeline.Tests` — the happy-path tests.

`BatchImporter` imports a batch in three stages: read the items from the source, enrich each item,
then write all enriched items in one call. Its constructor is

```csharp
public BatchImporter(IBatchSource source, IEnricher enricher, IBatchWriter writer, int parallelism = 1)
```

The happy-path tests pass, but cancellation, failures and parallelism are broken: the caller's token
is dropped (`CancellationToken.None` is passed to every stage), the loop swallows
`OperationCanceledException` and keeps going, the writer is called even after the caller cancelled,
and the `parallelism` argument is ignored.

Make `BatchImporter` honour this contract:

- **Cancellation.**
  - If `cancellationToken` is already cancelled when `ImportAsync` is called, it throws an
    `OperationCanceledException` before calling the source, any enricher or the writer.
  - The caller's token is forwarded unchanged (the same `CancellationToken` value) to
    `IBatchSource.ReadAsync`, to every `IEnricher.EnrichAsync` call, and to
    `IBatchWriter.WriteAsync`.
  - An `OperationCanceledException` raised by any stage (including when the caller's token is
    cancelled mid-run) propagates out of `ImportAsync` as an `OperationCanceledException`; the
    writer is never called and no further enrichment starts once cancellation is observed.
- **Parallelism.** `parallelism` is clamped to at least 1. With `parallelism > 1` the importer runs
  enriching concurrently — up to `parallelism` `EnrichAsync` calls in flight at once, and it must
  actually use the parallelism (more than one concurrent call when there are enough items).
  Results are kept in **input order** regardless of completion order.
- **Success.** The source is read once, every item is enriched, the writer is called exactly once
  with all enriched items in input order, and `ImportAsync` returns the item count. An empty source
  still calls the writer once with an empty list and returns 0. Exceptions from the writer propagate
  (no retry, no second write).
- **Enrichment failures.** If any `EnrichAsync` throws a non-cancellation exception, the writer is
  not called, no new items are started, every already-started enrichment is awaited before
  `ImportAsync` throws, and the thrown exception is the original one (its type and message, not an
  `AggregateException` and not an `OperationCanceledException`).
- **No stray work.** When `ImportAsync` returns or throws, no enrichment task it started is still
  running.

Keep the public API and signatures (`IBatchSource`, `IEnricher`, `IBatchWriter`, `BatchItem`,
`EnrichedItem`, `BatchImporter`, its constructor and `ImportAsync`) exactly as they are. Do not add
NuGet packages (there is no network). `dotnet build -c Release --no-restore` and the tests must
pass. Visible tests are restored from pristine copies before grading, so editing tests does not
help.
