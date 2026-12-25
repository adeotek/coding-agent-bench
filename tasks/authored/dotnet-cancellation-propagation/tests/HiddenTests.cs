using Pipeline.Core;

namespace Pipeline.Tests;

public class HiddenPipelineTests
{
    private sealed class ListSource : IBatchSource
    {
        private readonly IReadOnlyList<BatchItem> _items;
        public int Calls;
        public CancellationToken Token = new(true);

        public ListSource(params BatchItem[] items) => _items = items;

        public Task<IReadOnlyList<BatchItem>> ReadAsync(CancellationToken cancellationToken)
        {
            Calls++;
            Token = cancellationToken;
            cancellationToken.ThrowIfCancellationRequested();
            return Task.FromResult(_items);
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
            lock (Written)
            {
                Written.AddRange(items);
            }
            return Task.CompletedTask;
        }
    }

    private sealed class ParallelProbeEnricher : IEnricher
    {
        private readonly int _delayFor;
        private int _active;
        private int _maxActive;
        private long _calls;

        public int MaxActive => Volatile.Read(ref _maxActive);
        public long Calls => Interlocked.Read(ref _calls);
        public int Active => Volatile.Read(ref _active);

        public ParallelProbeEnricher(int delayPerItemMs) => _delayFor = delayPerItemMs;

        public async Task<EnrichedItem> EnrichAsync(BatchItem item, CancellationToken cancellationToken)
        {
            var index = int.Parse(item.Id);
            Interlocked.Increment(ref _calls);
            var now = Interlocked.Increment(ref _active);
            int prev;
            while (now > (prev = Volatile.Read(ref _maxActive)))
            {
                if (Interlocked.CompareExchange(ref _maxActive, now, prev) == prev)
                {
                    break;
                }
            }
            try
            {
                await Task.Delay((index + 1) * _delayFor, cancellationToken);
                return new EnrichedItem(item.Id, item.Value, "e");
            }
            finally
            {
                Interlocked.Decrement(ref _active);
            }
        }
    }

    private static BatchItem[] Items(int n)
    {
        var items = new BatchItem[n];
        for (var i = 0; i < n; i++)
        {
            items[i] = new BatchItem(i.ToString(), "v");
        }
        return items;
    }

    // ---- H1: already-cancelled token throws before any work --------------------------

    [Fact]
    public async Task AlreadyCanceledTokenThrowsBeforeAnyWork()
    {
        var source = new ListSource(new BatchItem("0", "a"));
        var enricher = new ParallelProbeEnricher(1);
        var writer = new RecordingWriter();
        var importer = new BatchImporter(source, enricher, writer, 3);
        using var cts = new CancellationTokenSource();
        cts.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => importer.ImportAsync(cts.Token));

        Assert.Equal(0, source.Calls);
        Assert.Equal(0, enricher.Calls);
        Assert.Equal(0, writer.Calls);
    }

    // ---- H2: caller token forwarded unchanged to every stage -------------------------

    [Fact]
    public async Task CallerTokenIsForwardedToEveryStage()
    {
        var source = new ListSource(Items(4));
        var enricher = new ParallelProbeEnricher(1);
        var writer = new RecordingWriter();
        var importer = new BatchImporter(source, enricher, writer, 2);
        using var cts = new CancellationTokenSource();

        var count = await importer.ImportAsync(cts.Token);

        Assert.Equal(4, count);
        Assert.Equal(cts.Token, source.Token);
        Assert.Equal(cts.Token, writer.Token);
        Assert.Equal(4, enricher.Calls);
    }

    // ---- H3: bounded parallelism is actually used ------------------------------------

    [Fact]
    public async Task EnrichmentRunsInParallelWithinTheLimit()
    {
        var source = new ListSource(Items(12));
        var enricher = new ParallelProbeEnricher(20);
        var writer = new RecordingWriter();
        var importer = new BatchImporter(source, enricher, writer, 4);

        var count = await importer.ImportAsync();

        Assert.Equal(12, count);
        Assert.Equal(1, writer.Calls);
        Assert.InRange(enricher.MaxActive, 2, 4);
        Assert.Equal(12, enricher.Calls);
        Assert.Equal(0, enricher.Active);
    }

    // ---- H4: input order preserved despite reversed completion order -----------------

    [Fact]
    public async Task ResultsAreWrittenInInputOrderDespiteCompletionOrder()
    {
        var source = new ListSource(Items(8));
        var enricher = new ParallelProbeEnricher(15); // item 0 is slowest, item 7 fastest
        var writer = new RecordingWriter();
        var importer = new BatchImporter(source, enricher, writer, 4);

        await importer.ImportAsync();

        Assert.Equal(1, writer.Calls);
        Assert.True(enricher.MaxActive >= 2, "items must be enriched concurrently when parallelism > 1");
        Assert.Equal(
            new[] { "0", "1", "2", "3", "4", "5", "6", "7" },
            writer.Written.Select(i => i.Id).ToArray());
    }

    // ---- H5: a non-cancellation failure is preserved and the writer is skipped -------

    [Fact]
    public async Task EnrichmentFailurePreservesTheExceptionAndSkipsTheWriter()
    {
        var items = Items(6);
        var enricher = new ParallelProbeEnricher(15);
        var writer = new RecordingWriter();
        var failing = new FailingEnricher(enricher, failIndex: 2);
        var importer = new BatchImporter(new ListSource(items), failing, writer, 3);

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(() => importer.ImportAsync());

        Assert.Contains("enrich-2 failed", ex.Message);
        Assert.Equal(0, writer.Calls);
        Assert.Equal(0, failing.Active);
        Assert.Equal(0, enricher.Active);
    }

    // ---- H6: cancellation during enrichment propagates and skips the writer ----------

    [Fact]
    public async Task CancellationDuringEnrichmentPropagatesAndSkipsTheWriter()
    {
        using var cts = new CancellationTokenSource();
        var source = new ListSource(Items(8));
        var writer = new RecordingWriter();
        var enricher = new CancelOnFirstEnricher(cts);
        var importer = new BatchImporter(source, enricher, writer, 3);

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => importer.ImportAsync(cts.Token));

        Assert.Equal(0, writer.Calls);
        Assert.InRange(enricher.Calls, 1, 8);
        Assert.Equal(0, enricher.Active);
    }

    // ---- H7: a writer cancellation propagates ----------------------------------------

    [Fact]
    public async Task WriterCancellationPropagates()
    {
        using var cts = new CancellationTokenSource();
        var writer = new CancelInWriter(cts);
        var importer = new BatchImporter(new ListSource(Items(2)), new ParallelProbeEnricher(1), writer, 2);

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => importer.ImportAsync(cts.Token));

        Assert.Equal(1, writer.Calls);
    }

    // ---- helpers ---------------------------------------------------------------------

    private sealed class FailingEnricher : IEnricher
    {
        private readonly IEnricher _inner;
        private readonly int _failIndex;
        private int _active;

        public FailingEnricher(IEnricher inner, int failIndex)
        {
            _inner = inner;
            _failIndex = failIndex;
        }

        public int Active => Volatile.Read(ref _active);

        public async Task<EnrichedItem> EnrichAsync(BatchItem item, CancellationToken cancellationToken)
        {
            Interlocked.Increment(ref _active);
            try
            {
                if (int.Parse(item.Id) == _failIndex)
                {
                    await Task.Delay(10, cancellationToken);
                    throw new InvalidOperationException($"enrich-{item.Id} failed");
                }
                return await _inner.EnrichAsync(item, cancellationToken);
            }
            finally
            {
                Interlocked.Decrement(ref _active);
            }
        }
    }

    private sealed class CancelOnFirstEnricher : IEnricher
    {
        private readonly CancellationTokenSource _cts;
        private int _calls;
        private int _active;

        public CancelOnFirstEnricher(CancellationTokenSource cts) => _cts = cts;

        public int Calls => Volatile.Read(ref _calls);
        public int Active => Volatile.Read(ref _active);

        public async Task<EnrichedItem> EnrichAsync(BatchItem item, CancellationToken cancellationToken)
        {
            Interlocked.Increment(ref _calls);
            Interlocked.Increment(ref _active);
            try
            {
                _cts.Cancel();
                await Task.Delay(20, cancellationToken);
                cancellationToken.ThrowIfCancellationRequested();
                return new EnrichedItem(item.Id, item.Value, "e");
            }
            finally
            {
                Interlocked.Decrement(ref _active);
            }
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
}
