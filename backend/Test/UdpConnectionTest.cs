using System.Net;
using System.Net.Sockets;
using System.Reflection;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using Moq;

[TestClass]
public class UdpConnectionTest
{
    // After a WiFi adapter reset the connected socket rejects every send. The connection must
    // replace it on its own and work in both directions again, without a new Open().
    [TestMethod]
    public async Task BrokenSocketShouldBeReplacedAndWorkInBothDirections()
    {
        // Arrange
        using var seat = new UdpClient(new IPEndPoint(IPAddress.Loopback, 0));
        using var sut = new UdpDeviceConnection((IPEndPoint)seat.Client.LocalEndPoint!, new Mock<IFrontendLogger>().Object);
        var received = new TaskCompletionSource();
        sut.DataReceived += (_, _) => received.TrySetResult();
        sut.Open();
        sut.Write(new byte[] { 1 }, 0, 1);
        var first = await seat.ReceiveAsync().WaitAsync(TimeSpan.FromSeconds(2));

        var socketField = typeof(UdpDeviceConnection).GetField("udpClient", BindingFlags.NonPublic | BindingFlags.Instance)!;
        ((UdpClient)socketField.GetValue(sut)!).Client.Shutdown(SocketShutdown.Send); // makes every further send fail

        // Act
        sut.Write(new byte[] { 2 }, 0, 1); // fails and replaces the socket
        sut.Write(new byte[] { 3 }, 0, 1);

        // Assert
        var second = await seat.ReceiveAsync().WaitAsync(TimeSpan.FromSeconds(2));
        CollectionAssert.AreEqual(new byte[] { 3 }, second.Buffer);
        Assert.AreNotEqual(first.RemoteEndPoint.Port, second.RemoteEndPoint.Port);

        await seat.SendAsync(new byte[] { 0xFF }, 1, second.RemoteEndPoint);
        await received.Task.WaitAsync(TimeSpan.FromSeconds(2));
        Assert.AreEqual(1, sut.BytesToRead);
    }
}
