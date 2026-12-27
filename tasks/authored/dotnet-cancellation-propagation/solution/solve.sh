#!/bin/bash
set -euo pipefail

# Thread the caller's token through every stage, enrich concurrently up to the
# parallelism limit while preserving input order, propagate the original
# non-cancellation exception (or the OperationCanceledException), skip the writer
# on any failure/cancellation, and await every started enrichment before returning.
cat > /app/pipeline/src/Pipeline.Core/BatchImporter.cs <<'EOF'
using System.Runtime.ExceptionServices;

namespace Pipeline.Core;

/// <summary>Reads a batch from a source, enriches every item, then writes the batch.</summary>
public sealed class BatchImporter
{
    private readonly IBatchSource _source;
    private readonly IEnricher _enricher;
    private readonly IBatchWriter _writer;
    private readonly int _parallelism;

    public BatchImporter(IBatchSource source, IEnricher enricher, IBatchWriter writer, int parallelism = 1)
    {
        _source = source;
        _enricher = enricher;
        _writer = writer;
        _parallelism = parallelism < 1 ? 1 : parallelism;
    }

    /// <summary>Imports one batch and returns the number of enriched items written.</summary>
    public async Task<int> ImportAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var items = await _source.ReadAsync(cancellationToken).ConfigureAwait(false);
        cancellationToken.ThrowIfCancellationRequested();

        var results = new EnrichedItem[items.Count];
        if (_parallelism == 1)
        {
            for (var i = 0; i < items.Count; i++)
            {
                cancellationToken.ThrowIfCancellationRequested();
                results[i] = await _enricher.EnrichAsync(items[i], cancellationToken).ConfigureAwait(false);
            }
        }
        else
        {
            await EnrichParallelAsync(items, results, cancellationToken).ConfigureAwait(false);
        }

        await _writer.WriteAsync(results, cancellationToken).ConfigureAwait(false);
        return results.Length;
    }

    private async Task EnrichParallelAsync(IReadOnlyList<BatchItem> items, EnrichedItem[] results, CancellationToken cancellationToken)
    {
        var gate = new SemaphoreSlim(_parallelism, _parallelism);
        var tasks = new Task[items.Count];
        var started = 0;
        var stateGate = new object();
        Exception? firstError = null;
        Exception? firstCancel = null;

        try
        {
            for (var i = 0; i < items.Count; i++)
            {
                lock (stateGate)
                {
                    if (firstError is not null || firstCancel is not null)
                    {
                        break;
                    }
                }
                try
                {
                    await gate.WaitAsync(cancellationToken).ConfigureAwait(false);
                }
                catch (OperationCanceledException ex)
                {
                    lock (stateGate)
                    {
                        firstCancel ??= ex;
                    }
                    break;
                }
                var index = i;
                tasks[started] = Task.Run(async () =>
                {
                    try
                    {
                        results[index] = await _enricher.EnrichAsync(items[index], cancellationToken)
                            .ConfigureAwait(false);
                    }
                    catch (OperationCanceledException ex)
                    {
                        lock (stateGate)
                        {
                            firstCancel ??= ex;
                        }
                    }
                    catch (Exception ex)
                    {
                        lock (stateGate)
                        {
                            firstError ??= ex;
                        }
                    }
                    finally
                    {
                        gate.Release();
                    }
                }, CancellationToken.None);
                started++;
            }
        }
        finally
        {
            // Wait for every enrichment that was started before surfacing any result.
            var inFlight = new Task[started];
            Array.Copy(tasks, inFlight, started);
            await Task.WhenAll(inFlight).ConfigureAwait(false);
        }

        if (firstError is not null)
        {
            ExceptionDispatchInfo.Capture(firstError).Throw();
        }
        if (firstCancel is not null)
        {
            ExceptionDispatchInfo.Capture(firstCancel).Throw();
        }
        cancellationToken.ThrowIfCancellationRequested();
    }
}
EOF

cd /app/pipeline
dotnet test tests/Pipeline.Tests/Pipeline.Tests.csproj -c Release --no-restore --nologo
