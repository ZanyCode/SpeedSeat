using System.Data.Common;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.VisualStudio.TestTools.UnitTesting;

[TestClass]
public class SpeedseatSettingsTest
{
    private class CommandCounter : DbCommandInterceptor
    {
        public int Count;

        public override InterceptionResult<DbDataReader> ReaderExecuting(DbCommand command, CommandEventData eventData, InterceptionResult<DbDataReader> result)
        {
            Interlocked.Increment(ref Count);
            return result;
        }
    }

    // Every motor position reads about ten settings, so repeated reads must not touch SQLite.
    [TestMethod]
    public void RepeatedReadsAreServedFromMemoryAndWritesAreKept()
    {
        using var connection = new SqliteConnection("Data Source=:memory:");
        connection.Open();
        var counter = new CommandCounter();
        using var services = new ServiceCollection()
            .AddDbContext<SpeedseatContext>(options => options.UseSqlite(connection).AddInterceptors(counter))
            .BuildServiceProvider();
        var scopeFactory = services.GetRequiredService<IServiceScopeFactory>();
        var settings = new SpeedseatSettings(scopeFactory);

        Assert.AreEqual(2, settings.BackMotorIdx);
        int readsAfterFirst = counter.Count;
        Assert.IsTrue(readsAfterFirst > 0);
        for (int i = 0; i < 100; i++)
            Assert.AreEqual(2, settings.BackMotorIdx);
        Assert.AreEqual(readsAfterFirst, counter.Count);

        settings.BackMotorIdx = 1;
        Assert.AreEqual(1, settings.BackMotorIdx);
        Assert.AreEqual(1, new SpeedseatSettings(scopeFactory).BackMotorIdx, "the new value must also be stored in the database");
    }
}
