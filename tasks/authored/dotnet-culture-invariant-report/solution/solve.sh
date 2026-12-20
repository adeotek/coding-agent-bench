#!/bin/bash
set -euo pipefail

# Formatting and parsing ride the current culture; the report wire format is invariant ASCII.
cat > /app/reports/src/Reports/Summary.cs <<'EOF'
using System.Globalization;

namespace Reports;

/// <summary>
/// Signed amount formatting and parsing for the report wire format. The contract is
/// culture-invariant ASCII: N0 grouping with ',' and '-' sign; fixed currency text is
/// '$' plus the absolute amount with two decimals ('-$1,234.00' for negative values);
/// parsing accepts invariant NumberStyles.Number text.
/// </summary>
public static class Summary
{
    public static string Format(decimal amount)
    {
        var number = amount.ToString("N0", CultureInfo.InvariantCulture);
        var absolute = Math.Abs(amount).ToString("N2", CultureInfo.InvariantCulture);
        var currency = (amount < 0 ? "-$" : "$") + absolute;
        return $"{number} ({currency})";
    }

    public static string FixedText(decimal amount)
    {
        return amount.ToString("F2", CultureInfo.InvariantCulture);
    }

    public static bool TryParse(string text, out decimal amount)
    {
        return decimal.TryParse(text, NumberStyles.Number, CultureInfo.InvariantCulture, out amount);
    }
}
EOF

cd /app/reports
dotnet test tests/Reports.Tests/Reports.Tests.csproj -c Release --no-restore --nologo
