`/app/dispatch` is a four-project .NET 11 solution:

- `src/Dispatch.Core` — abstractions: `IRequestContext` / `RequestContext` (per-request `RequestId`
  and `Tenant`), `Order`, `IOrderRepository`, `IOrderService`, `IScopeAudit`, `ITrackedResource`,
  `IDispatchRuntime`.
- `src/Dispatch.Infra` — `InMemoryOrderRepository` (process-wide storage), `OrderService` (stamps
  orders with the tenant of the request context it was built for), `ScopeAudit` (counts created and
  disposed tracked resources), `TrackedResource` (a scoped, disposable resource that records its
  creation and disposal in the audit).
- `src/Dispatch.Runtime` — `DispatchRuntime` (`IDispatchRuntime`): `RunRequest` runs one request
  handler inside a request scope; `RunPumpAsync` runs `batches` background batches, each placing one
  order for the given tenant.
- `src/Dispatch.Api` — the composition root: `DispatchSetup.AddDispatch(IServiceCollection)`.
- `tests/Dispatch.Tests` — the happy-path tests.

The single-request tests pass, but the composition is wrong in production: concurrent requests
bleed tenants into each other, request scopes are never released (the audit's created and disposed
counts diverge, and disposing the provider does not release what a request built), the background
pump stops working as soon as the request lifetimes are separated from its own, and enabling
container scope validation breaks startup/resolution.

Make the composition and runtime honour this contract:

- `AddDispatch` must produce a container that builds successfully with
  `new ServiceProviderOptions { ValidateScopes = true, ValidateOnBuild = true }` and resolves
  `IDispatchRuntime` from the root without throwing.
- `IRequestContext`, `IOrderService` and `ITrackedResource` are per-scope: two scopes never share
  them. `IOrderRepository`, `IScopeAudit` and `IDispatchRuntime` are process-wide singletons.
- `RunRequest(tenant, handler)` creates a scope, sets the tenant on that scope's
  `IRequestContext`, invokes the handler with that scope's `IServiceProvider`, and disposes the
  scope when the handler returns **or throws** — so every `ITrackedResource` created by the scope
  is disposed (the audit's `Created` equals `Disposed` after the call) and nothing leaks.
- Requests are isolated: a handler resolved for tenant A keeps seeing tenant A for its whole
  duration even while other requests (other tenants) run concurrently; orders it places carry
  tenant A. The repository is shared, so orders placed in one request are visible in another.
- `RunPumpAsync(tenant, batches, cancellationToken)` runs each batch in its own scope (setting the
  tenant on that scope's context, resolving that scope's `IOrderService` and placing one order
  `pump-<i>`), returns the number of orders placed, disposes every scope it creates (audit created
  == disposed == batches), and honours cancellation: a cancelled token throws
  `OperationCanceledException` before creating another scope.

Keep the public API and signatures (`IRequestContext`, `RequestContext`, `Order`, `IOrderRepository`,
`IOrderService`, `IScopeAudit`, `ITrackedResource`, `IDispatchRuntime`, `InMemoryOrderRepository`,
`OrderService`, `ScopeAudit`, `TrackedResource`, `DispatchRuntime`, `DispatchSetup.AddDispatch`)
exactly as they are; project names stay as they are. Do not add NuGet packages (no network; DI comes
from the existing framework reference). `dotnet build -c Release --no-restore` and the tests must
pass. Visible tests are restored from pristine copies before grading, so editing tests does not
help.
