#!/bin/bash
set -euo pipefail

# Thread the caller's token through every stage, check it before each unit of work,
# and let OperationCanceledException propagate instead of swallowing it.
cat > /app/pipeline/src/Pipeline.Core/BatchImporter.cs <<'EOF'
namespace Pipeline.Core;

/// <summary>Reads a batch from a source, enriches every item, then writes the batch.</summary>
public sealed class BatchImporter
{
    private readonly IBatchSource _source;
    private readonly IEnricher _enricher;
    private readonly IBatchWriter _writer;

    public BatchImporter(IBatchSource source, IEnricher enricher, IBatchWriter writer)
    {
        _source = source;
        _enricher = enricher;
        _writer = writer;
    }

    /// <summary>Imports one batch and returns the number of enriched items written.</summary>
    public async Task<int> ImportAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var items = await _source.ReadAsync(cancellationToken);
        var enriched = new List<EnrichedItem>(items.Count);
        foreach (var item in items)
        {
            cancellationToken.ThrowIfCancellationRequested();
            enriched.Add(await _enricher.EnrichAsync(item, cancellationToken));
        }
        cancellationToken.ThrowIfCancellationRequested();
        await _writer.WriteAsync(enriched, cancellationToken);
        return enriched.Count;
    }
}
EOF

cd /app/pipeline
dotnet test tests/Pipeline.Tests/Pipeline.Tests.csproj -c Release --no-restore --nologo
