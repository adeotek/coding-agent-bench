`/app/dispatch` is a three-project .NET 11 solution:

- `src/Dispatch.Core` — domain types and abstractions: `IRequestContext` / `RequestContext`
  (per-request `RequestId` and `Tenant`), `Order`, `IOrderRepository`, `IOrderService`.
- `src/Dispatch.Infra` — `InMemoryOrderRepository` (process-wide shared state) and `OrderService`
  (stamps every order with the tenant from the `IRequestContext` it was constructed with).
- `src/Dispatch.Api` — `DispatchSetup.AddDispatch(IServiceCollection)` — the composition root.
- `tests/Dispatch.Tests` — the happy-path tests.

The single-scope tests pass, but the service lifetimes are wrong: `IRequestContext` is registered
as a singleton and `IOrderService` (which depends on `IRequestContext`) is a singleton too, so every
DI scope shares one context and the last tenant set wins; the container would also reject the
captive dependency under scope validation.

Fix the composition so the contract holds:

- `AddDispatch` registers `IRequestContext` and `IOrderService` **scoped** (a fresh instance per
  `IServiceScope`) and `IOrderRepository` **singleton** (shared across scopes).
- `BuildServiceProvider(new ServiceProviderOptions { ValidateScopes = true, ValidateOnBuild = true })`
  must succeed and resolving from a scope must not throw.
- Two scopes get different `IRequestContext` and `IOrderService` instances.
- An `IOrderService` resolved in scope A stamps orders with scope A's tenant even after scope B
  has set a different tenant; an order placed in scope A is visible via `IOrderService.Get` in
  scope B (the repository is shared), keeping the tenant it was created with.
- Single-scope behaviour (visible tests) stays correct.

Keep the public API and signatures (`IRequestContext`, `RequestContext`, `Order`, `IOrderRepository`,
`IOrderService`, `InMemoryOrderRepository`, `OrderService`, `DispatchSetup.AddDispatch`) exactly as
they are. Do not add NuGet packages (there is no network; DI comes from the framework reference
already present). `dotnet build -c Release --no-restore` and the tests must pass. Visible tests are
restored from pristine copies before grading, so editing tests does not help.
