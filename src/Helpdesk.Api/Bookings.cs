namespace Helpdesk.Api;

public sealed record Resource(string Id, string Kind, string Name, string Zone, int Capacity);
public sealed record Booking(Guid Id, Guid OwnerId, string[] ResourceIds, DateTimeOffset Start,
    DateTimeOffset End, string Kind, bool Cancelled = false);
public sealed record BookingEvent(Guid BookingId, Guid ActorId, string Action, DateTimeOffset At);
public sealed record ReserveRequest(string[]? ResourceIds, DateTimeOffset Start, DateTimeOffset End);

public static class Bookings
{
    // Stable inventory IDs also apply to stores created before the booking module.
    private static readonly Resource[] Catalog =
    [
        new("a201", "room", "Аудитория 201", "Корпус А", 32),
        new("a305", "room", "Переговорная 305", "Корпус А", 8),
        new("p01", "equipment", "Проектор 01", "Медиатека", 1),
        new("m01", "equipment", "Комплект микрофонов 01", "Медиатека", 1),
        new("w01", "desk", "Рабочее место 01", "Коворкинг Б", 1),
        new("w02", "desk", "Рабочее место 02", "Коворкинг Б", 1)
    ];

    public static void MapBookings(this RouteGroupBuilder api)
    {
        api.MapGet("/resources", (DateTimeOffset? start, DateTimeOffset? end, string? kind, Store db) =>
            db.ReadAsync(state =>
            {
                if (start.HasValue != end.HasValue) throw new ApiError(400, "incomplete_interval");
                if (start.HasValue) ValidateInterval(start.Value, end!.Value);
                if (kind is not (null or "room" or "equipment" or "desk"))
                    throw new ApiError(400, "invalid_resource_kind");
                return Catalog.Where(r => (kind == null || r.Kind == kind) &&
                    (!start.HasValue || !Busy(state, r.Id, start.Value, end!.Value))).ToArray();
            }));

        api.MapPost("/bookings", (ReserveRequest input, HttpContext http, Store db) =>
            Reserve(input, http, db, maintenance: false));
        api.MapPost("/maintenance", (ReserveRequest input, HttpContext http, Store db) =>
            Reserve(input, http, db, maintenance: true));
        api.MapGet("/bookings", (HttpContext http, Store db) => db.ReadAsync(state =>
        {
            var actor = Rules.Actor(state, http);
            return state.Bookings.Where(b => Visible(actor, b)).OrderBy(b => b.Start).ToArray();
        }));
        api.MapGet("/bookings/{id:guid}", (Guid id, HttpContext http, Store db) => db.ReadAsync(state =>
            Find(state, Rules.Actor(state, http), id)));
        api.MapPost("/bookings/{id:guid}/cancel", (Guid id, HttpContext http, Store db) =>
            db.WriteAsync(state =>
            {
                var actor = Rules.Actor(state, http);
                var booking = Find(state, actor, id);
                if (booking.Cancelled || booking.Start <= DateTimeOffset.UtcNow)
                    throw new ApiError(409, "booking_not_cancellable");
                var cancelled = booking with { Cancelled = true };
                state.Bookings[state.Bookings.IndexOf(booking)] = cancelled;
                state.BookingAudit.Add(new(id, actor.Id, "cancelled", DateTimeOffset.UtcNow));
                return cancelled;
            }));
        api.MapGet("/bookings/audit", (HttpContext http, Store db) => db.ReadAsync(state =>
        {
            if (Rules.Actor(state, http).Role != "operator") throw new ApiError(403, "operator_role_required");
            return state.BookingAudit.ToArray();
        }));
    }

    private static async Task<IResult> Reserve(ReserveRequest input, HttpContext http, Store db, bool maintenance)
    {
        var booking = await db.WriteAsync(state =>
        {
            var actor = Rules.Actor(state, http);
            if (actor.Role != (maintenance ? "operator" : "user")) throw new ApiError(403, "role_required");
            ValidateInterval(input.Start, input.End);
            var ids = input.ResourceIds;
            if (ids is null || ids.Length == 0 || ids.Length > Catalog.Length ||
                ids.Distinct().Count() != ids.Length || ids.Any(id => !Catalog.Any(r => r.Id == id)))
                throw new ApiError(400, "invalid_resources");
            if (ids.Any(id => Busy(state, id, input.Start, input.End))) throw new ApiError(409, "resource_busy");
            var result = new Booking(Guid.NewGuid(), actor.Id, ids, input.Start.ToUniversalTime(),
                input.End.ToUniversalTime(), maintenance ? "maintenance" : "reservation");
            state.Bookings.Add(result);
            state.BookingAudit.Add(new(result.Id, actor.Id, result.Kind, DateTimeOffset.UtcNow));
            return result;
        });
        return Results.Created($"/bookings/{booking.Id}", booking);
    }

    private static void ValidateInterval(DateTimeOffset start, DateTimeOffset end)
    {
        var now = DateTimeOffset.UtcNow;
        if (start <= now || end <= start || end - start > TimeSpan.FromHours(12) || end > now.AddDays(90))
            throw new ApiError(400, "invalid_interval");
    }

    private static bool Busy(State state, string id, DateTimeOffset start, DateTimeOffset end) =>
        state.Bookings.Any(b => !b.Cancelled && b.Start < end && start < b.End && b.ResourceIds.Contains(id));

    private static bool Visible(User actor, Booking booking) => actor.Role == "operator" || booking.OwnerId == actor.Id;

    private static Booking Find(State state, User actor, Guid id) =>
        state.Bookings.SingleOrDefault(b => b.Id == id && Visible(actor, b)) ?? throw new ApiError(404, "booking_not_found");
}
