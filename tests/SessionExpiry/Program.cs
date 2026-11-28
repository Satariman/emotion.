using Helpdesk.Api;

var clock = new TestClock();
var sessions = new Sessions(clock);
var user = Guid.NewGuid();
var bearer = "Bearer " + sessions.Create(user);
clock.Now = clock.Now.AddMinutes(30).AddTicks(-1);
if (sessions.Resolve(bearer) != user) throw new Exception("Session expired early");
clock.Now = clock.Now.AddTicks(1);
if (sessions.Resolve(bearer) != null) throw new Exception("Expired session accepted");
Console.WriteLine("TTL: valid one tick before 30 minutes, rejected at the boundary.");

sealed class TestClock : TimeProvider
{
    public DateTimeOffset Now { get; set; } = DateTimeOffset.UnixEpoch;
    public override DateTimeOffset GetUtcNow() => Now;
}
