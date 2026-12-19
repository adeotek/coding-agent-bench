`/app/reports` is a .NET 11 solution with a `Reports` library and an xUnit test project
(`tests/Reports.Tests`; the NuGet restore is already baked into the image, so use
`dotnet test tests/Reports.Tests/Reports.Tests.csproj -c Release --no-restore`).

`Reports.Summary` renders and parses signed amounts for a fixed report wire format. The contract is
ASCII and culture-invariant regardless of the machine/process culture:

- `Summary.Format(amount)` returns `<N0> (<currency>)` with `,` grouping, invariant digits, and `$`
  before the absolute amount with two decimals: `1234m` → `1,234 ($1,234.00)`, `-1234m` →
  `-1,234 (-$1,234.00)`.
- `Summary.FixedText(amount)` returns invariant `F2`: `-1234.5m` → `-1234.50`.
- `Summary.TryParse(text, out amount)` accepts invariant `NumberStyles.Number` text such as
  `"-1,234"`, `"-1,234.50"` or `"2,345,678.90"` and returns the matching `decimal`, whatever the
  current culture is. Culture-specific forms such as `"1.234,56"` must be rejected.

The tests currently only use positive amounts under the container's default culture, so they pass.
Under other cultures (`sv-SE`, `ar-SA`, `de-DE`) and with negative amounts the formatting and parsing
diverge from the contract.

Fix `Reports.Summary` so the contract holds under every `CurrentCulture`, and keep the existing
visible tests passing. Do not change the public method signatures, do not add packages, and do not rely
on network access. The visible test file is restored from a pristine copy before grading, so editing
tests does not help.
