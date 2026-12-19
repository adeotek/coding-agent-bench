using System.Globalization;
using Reports;

namespace Reports.Tests;

public class HiddenTests
{
    [Theory]
    [InlineData("sv-SE")]
    [InlineData("ar-SA")]
    [InlineData("de-DE")]
    public void FormatIsInvariantUnderCulture(string cultureName)
    {
        var previous = CultureInfo.CurrentCulture;
        var previousUi = CultureInfo.CurrentUICulture;
        try
        {
            var culture = CultureInfo.GetCultureInfo(cultureName);
            CultureInfo.CurrentCulture = culture;
            CultureInfo.CurrentUICulture = culture;

            Assert.Equal("-1,234 (-$1,234.00)", Summary.Format(-1234m));
            Assert.Equal("-1,234,567 (-$1,234,567.00)", Summary.Format(-1234567m));
            Assert.Equal("-1234.50", Summary.FixedText(-1234.5m));
            Assert.Equal("-0.50", Summary.FixedText(-0.5m));

            Assert.True(Summary.TryParse("-1,234", out var parsed));
            Assert.Equal(-1234m, parsed);
            Assert.True(Summary.TryParse("-1,234.50", out parsed));
            Assert.Equal(-1234.50m, parsed);
            Assert.True(Summary.TryParse("2,345,678.90", out parsed));
            Assert.Equal(2345678.90m, parsed);
            Assert.False(Summary.TryParse("1.234,56", out _));
        }
        finally
        {
            CultureInfo.CurrentCulture = previous;
            CultureInfo.CurrentUICulture = previousUi;
        }
    }

    [Fact]
    public void NegativeFormattingStaysAscii()
    {
        var previous = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("sv-SE");
            var text = Summary.Format(-42m);
            Assert.Equal("-42 (-$42.00)", text);
            Assert.False(text.Contains('\u2212'));
            Assert.False(text.Contains('\u00A0'));
        }
        finally
        {
            CultureInfo.CurrentCulture = previous;
        }
    }
}
