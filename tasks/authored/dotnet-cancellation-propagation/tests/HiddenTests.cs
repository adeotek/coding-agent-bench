using Pipeline.Core;

namespace Pipeline.Tests;

public class HiddenCancellationTests
{
    private sealed class RecordingSource : IBatchSource
    {
        private readonly IReadOnlyList<BatchItem> _items;
        public int Calls;
        public CancellationToken Token = new(true);

        public RecordingSource(params BatchItem[] items) => _items = items;

        public Task<IReadOnlyList<BatchItem>> ReadAsync(CancellationToken cancellationToken)
        {
            Calls++;
            Token = cancellationToken;
            cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(_items);
        }
    }

    private sealed class RecordingEnricher : IEnricher
    {
        public int Calls;
        public readonly List<CancellationToken> Tokens = new();

        public Task<EnrichedItem> EnrichAsync(BatchItem item, CancellationToken cancellationToken)
        {
            Calls++;
            Tokens.Add(cancellationToken);
            cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(new EnrichedItem(item.Id, item.Value, "e"));
        }
    }

    private sealed class RecordingWriter : IBatchWriter
    {
        public int Calls;
        public CancellationToken Token = new(true);
        public readonly List<EnrichedItem> Written = new();

        public Task WriteAsync(IReadOnlyList<EnrichedItem> items, CancellationToken cancellationToken)
        {
            Calls++;
            Token = cancellationToken;
            cancellationToken.ThrowIfCancellationRequested();
            Written.AddRange(items);
            return Task.CompletedTask;
        }
    }

    private sealed class CancelOnSecondEnricher : IEnricher
    {
        private readonly CancellationTokenSource _cts;
        public int Calls;

        public CancelOnSecondEnricher(CancellationTokenSource cts) => _cts = cts;

        public Task<EnrichedItem> EnrichAsync(BatchItem item, CancellationToken cancellationToken)
        {
            Calls++;
            if (Calls == 2)
            {
                _cts.Cancel();
                cancellationToken.ThrowIfCancellationRequested();
            }
            return Task.FromResult(new EnrichedItem(item.Id, item.Value, "e"));
        }
    }

    private sealed class CancelInWriter : IBatchWriter
    {
        private readonly CancellationTokenSource _cts;
        public int Calls;

        public CancelInWriter(CancellationTokenSource cts) => _cts = cts;

        public Task WriteAsync(IReadOnlyList<EnrichedItem> items, CancellationToken cancellationToken)
        {
            Calls++;
            _cts.Cancel();
            cancellationToken.ThrowIfCancellationRequested();
            return Task.CompletedTask;
        }
    }

    [Fact]
    public async Task AlreadyCanceledTokenThrowsBeforeAnyWork()
    {
        var source = new RecordingSource(new BatchItem("1", "a"));
        var enricher = new RecordingEnricher();
        var writer = new RecordingWriter();
        var importer = new BatchImporter(source, enricher, writer);
        using var cts = new CancellationTokenSource();
        cts.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => importer.ImportAsync(cts.Token));

        Assert.Equal(0, source.Calls);
        Assert.Equal(0, enricher.Calls);
        Assert.Equal(0, writer.Calls);
    }

    [Fact]
    public async Task CallerTokenIsForwardedToEveryStage()
    {
        var source = new RecordingSource(new BatchItem("1", "a"), new BatchItem("2", "b"));
        var enricher = new RecordingEnricher();
        var writer = new RecordingWriter();
        var importer = new BatchImporter(source, enricher, writer);
        using var cts = new CancellationTokenSource();

        var count = await importer.ImportAsync(cts.Token);

        Assert.Equal(2, count);
        Assert.Equal(cts.Token, source.Token);
        Assert.Equal(2, enricher.Tokens.Count);
        Assert.All(enricher.Tokens, token => Assert.Equal(cts.Token, token));
        Assert.Equal(cts.Token, writer.Token);
    }

    [Fact]
    public async Task CancellationDuringEnrichmentStopsAndSkipsWriter()
    {
        using var cts = new CancellationTokenSource();
        var source = new RecordingSource(new BatchItem("1", "a"), new BatchItem("2", "b"), new BatchItem("3", "c"));
        var enricher = new CancelOnSecondEnricher(cts);
        var writer = new RecordingWriter();
        var importer = new BatchImporter(source, enricher, writer);

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => importer.ImportAsync(cts.Token));

        Assert.Equal(2, enricher.Calls);
        Assert.Equal(0, writer.Calls);
    }

    [Fact]
    public async Task WriterCancellationIsPropagated()
    {
        using var cts = new CancellationTokenSource();
        var source = new RecordingSource(new BatchItem("1", "a"));
        var enricher = new RecordingEnricher();
        var writer = new CancelInWriter(cts);
        var importer = new BatchImporter(source, enricher, writer);

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => importer.ImportAsync(cts.Token));

        Assert.Equal(1, writer.Calls);
    }
}
