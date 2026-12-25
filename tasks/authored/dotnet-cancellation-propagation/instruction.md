`/app/pipeline` is a small .NET 11 solution:

- `src/Pipeline.Core` — abstractions (`IBatchSource`, `IEnricher`, `IBatchWriter`, `BatchItem`,
  `EnrichedItem`) and `BatchImporter.ImportAsync(CancellationToken cancellationToken = default)`.
- `tests/Pipeline.Tests` — the happy-path tests.

`BatchImporter` imports a batch in three stages: read the items from the source, enrich each item in
order, then write all enriched items in one call. The happy-path tests pass, but cancellation is
broken: the caller's token is dropped (`CancellationToken.None` is passed to every stage), the loop
swallows `OperationCanceledException` and keeps going, and the writer is called even after the
caller cancelled.

Make cancellation honest:

- If `cancellationToken` is already cancelled when `ImportAsync` is called, it throws an
  `OperationCanceledException` **before** calling the source, any enricher or the writer.
- The caller's token is forwarded unchanged to `IBatchSource.ReadAsync`, to every
  `IEnricher.EnrichAsync` call and to `IBatchWriter.WriteAsync`.
- An `OperationCanceledException` raised by any stage (including when the caller's token is
  cancelled mid-run) propagates out of `ImportAsync` unchanged: remaining items are not enriched,
  the writer is not called, and nothing is swallowed.
- On success the source is read once, every item is enriched in order, the writer is called once
  with all enriched items, and `ImportAsync` returns the enriched count.

Keep the public API and signatures (`IBatchSource`, `IEnricher`, `IBatchWriter`, `BatchItem`,
`EnrichedItem`, `BatchImporter` and its constructor and `ImportAsync` signature) exactly as they
are. Do not add NuGet packages (there is no network). `dotnet build -c Release --no-restore` and the
tests must pass. Visible tests are restored from pristine copies before grading, so editing tests
does not help.
