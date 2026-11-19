using System.Text.Json;

namespace Helpdesk.Api;

// One process owns the file. All checks and writes share the same critical section.
public sealed class Store
{
    private readonly SemaphoreSlim gate = new(1, 1);
    private readonly string path;
    private readonly IConfiguration settings;
    private State state = new();
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { WriteIndented = true };
    public Store(IConfiguration config, IWebHostEnvironment environment)
    {
        settings = config;
        path = Path.GetFullPath(config["HELPDESK_DATA_PATH"] ?? Path.Combine(environment.ContentRootPath, "data", "store.json"));
    }
    public async Task InitializeAsync()
    {
        if (File.Exists(path))
        {
            state = JsonSerializer.Deserialize<State>(await File.ReadAllTextAsync(path), Json)
                ?? throw new InvalidDataException("Invalid data store");
            if (state.CredentialVersion == 1) return;
            if (state.CredentialVersion != 0) throw new InvalidDataException("Unsupported credential version");
        }
        // Rotate the three public EK1 credentials on upgrade, retaining users' IDs and tickets.
        foreach (var (login, role) in new[] { ("alice", "user"), ("bob", "user"), ("operator", "operator") })
        {
            var key = $"CAMPUS_{login.ToUpperInvariant()}_PASSWORD";
            var password = settings[key];
            if (!Rules.Text(password, 16, 256)) throw new InvalidOperationException($"Set {key} for bootstrap.");
            var index = state.Users.FindIndex(u => u.Login == login);
            var user = index < 0 ? new User(Guid.NewGuid(), login, role, "") : state.Users[index];
            var updated = user with { PasswordHash = Sessions.Hasher.HashPassword(user, password!) };
            if (index < 0) state.Users.Add(updated);
            else state.Users[index] = updated;
        }
        state.CredentialVersion = 1;
        await SaveAsync(state);
    }
    public async Task<T> ReadAsync<T>(Func<State, T> read)
    {
        await gate.WaitAsync();
        try { return read(state); }
        finally { gate.Release(); }
    }
    public async Task<T> WriteAsync<T>(Func<State, T> write)
    {
        await gate.WaitAsync();
        try
        {
            var working = JsonSerializer.Deserialize<State>(JsonSerializer.Serialize(state, Json), Json)!;
            var result = write(working);
            await SaveAsync(working);
            state = working;
            return result;
        }
        finally { gate.Release(); }
    }
    private async Task SaveAsync(State value)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            await File.WriteAllTextAsync(temporary, JsonSerializer.Serialize(value, Json));
            File.Move(temporary, path, overwrite: true);
        }
        finally { if (File.Exists(temporary)) File.Delete(temporary); }
    }
}
