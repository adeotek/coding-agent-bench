using Pipeline.Core;

namespace Pipeline.Tests;

public class BatchImporterTests
{
    private sealed class FakeSource : IBatchSource
    {
        private readonly IReadOnlyList<BatchItem> _items;
        public int Calls;
        public FakeSource(params BatchItem[] items) => _items = items;

        public Task<IReadOnlyList<BatchItem>> ReadAsync(CancellationToken cancellationToken)
        {
            Calls++;
            return Task.FromResult(_items);
        }
    }

    private sealed class FakeEnricher : IEnricher
    {
        public Task<EnrichedItem> EnrichAsync(BatchItem item, CancellationToken cancellationToken) =>
            Task.FromResult(new EnrichedItem(item.Id, item.Value, "enriched"));
    }

    private sealed class FakeWriter : IBatchWriter
    {
        public int Calls;
        public IReadOnlyList<EnrichedItem> Last = Array.Empty<EnrichedItem>();

        public Task WriteAsync(IReadOnlyList<EnrichedItem> items, CancellationToken cancellationToken)
        {
            Calls++;
            Last = items;
            return Task.CompletedTask;
        }
    }

    private sealed class ThrowingWriter : IBatchWriter
    {
        public Task WriteAsync(IReadOnlyList<EnrichedItem> items, CancellationToken cancellationToken) =>
            throw new InvalidOperationException("disk full");
    }

    [Fact]
    public async Task ImportsAllItemsInOrder()
    {
        var source = new FakeSource(new BatchItem("1", "a"), new BatchItem("2", "b"), new BatchItem("3", "c"));
        var writer = new FakeWriter();
        var importer = new BatchImporter(source, new FakeEnricher(), writer);

        var count = await importer.ImportAsync();

        Assert.Equal(3, count);
        Assert.Equal(1, writer.Calls);
        Assert.Equal(3, writer.Last.Count);
        Assert.Equal(new[] { "1", "2", "3" }, writer.Last.Select(i => i.Id).ToArray());
        Assert.All(writer.Last, i => Assert.Equal("enriched", i.Tag));
    }

    [Fact]
    public async Task SourceIsReadOnce()
    {
        var source = new FakeSource(new BatchItem("1", "a"));
        var writer = new FakeWriter();
        var importer = new BatchImporter(source, new FakeEnricher(), writer);

        await importer.ImportAsync();

        Assert.Equal(1, source.Calls);
    }

    [Fact]
    public async Task EmptySourceWritesAnEmptyBatch()
    {
        var source = new FakeSource();
        var writer = new FakeWriter();
        var importer = new BatchImporter(source, new FakeEnricher(), writer);

        var count = await importer.ImportAsync();

        Assert.Equal(0, count);
        Assert.Equal(1, writer.Calls);
        Assert.Empty(writer.Last);
    }

    [Fact]
    public async Task WriterExceptionsPropagate()
    {
        var source = new FakeSource(new BatchItem("1", "a"));
        var importer = new BatchImporter(source, new FakeEnricher(), new ThrowingWriter());

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(() => importer.ImportAsync());
        Assert.Contains("disk full", ex.Message);
    }
}
