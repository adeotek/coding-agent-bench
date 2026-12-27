#!/bin/bash
set -euo pipefail

# The request context belongs to one DI scope and so does the order service that
# captures it; only the repository is process-wide.
cat > /app/dispatch/src/Dispatch.Api/DispatchSetup.cs <<'EOF'
using Dispatch.Core;
using Dispatch.Infra;
using Microsoft.Extensions.DependencyInjection;

namespace Dispatch.Api;

/// <summary>Composition root of the dispatch service.</summary>
public static class DispatchSetup
{
    /// <summary>Registers the dispatch services.</summary>
    public static IServiceCollection AddDispatch(this IServiceCollection services)
    {
        services.AddScoped<IRequestContext, RequestContext>();
        services.AddSingleton<IOrderRepository, InMemoryOrderRepository>();
        services.AddScoped<IOrderService, OrderService>();
        return services;
    }
}
EOF

cd /app/dispatch
dotnet test tests/Dispatch.Tests/Dispatch.Tests.csproj -c Release --no-restore --nologo
