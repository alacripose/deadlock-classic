using System.Globalization;
using System.Text.Json;
using DeadworksManaged.Api;

namespace DeadlockClassic.NoComeback;

public sealed class NoComebackPlugin : DeadworksPluginBase
{
    public override string Name => "Deadlock Classic No Comeback";

    static readonly (string Name, string Value)[] Targets =
    {
        ("citadel_player_gold_comeback_multiplier", "0"),
        ("citadel_player_gold_comeback_npc_max_mutliplier_value", "1"),
        ("citadel_comeback_redirect_fraction", "0"),
        ("citadel_secure_gold_behind_max_bonus", "0"),
        ("citadel_allow_biased_urn_pickups", "0"),
        ("citadel_player_spawn_time_rich_nw_penalty_min_ramp_pct", "0"),
        ("citadel_player_spawn_time_rich_nw_penalty_max_ramp_pct", "0"),
        ("citadel_player_spawn_time_rich_nw_penalty_min_ramp_extratime", "0"),
        ("citadel_player_spawn_time_rich_nw_penalty_max_ramp_extratime", "0"),
        ("citadel_tick_gold_deficit_max_multiplier", "1"),
        ("citadel_tick_gold_deficit_max_ratio", "1.01"),
    };

    static readonly string[] Watch =
    {
        "citadel_tick_gold_deficit_max_multiplier",
        "citadel_tick_gold_deficit_max_ratio",
        "citadel_trailingteam_bias_threshold_min",
        "citadel_trailingteam_bias_threshold_max",
        "citadel_idol_think_bias_interval",
    };

    public override void OnLoad(bool isReload) => Apply(isReload ? "reload" : "load");

    public override void OnStartupServer() => Apply("startup");

    static string Canonical(string? value)
    {
        var text = (value ?? string.Empty).Trim().ToLowerInvariant();
        return text switch
        {
            "1" or "true" => "true",
            "0" or "false" => "false",
            _ => text,
        };
    }

    static bool Matches(string? after, string? target)
    {
        if (after is null || target is null)
            return false;
        if (double.TryParse(after, NumberStyles.Float, CultureInfo.InvariantCulture, out var actual)
            && double.TryParse(target, NumberStyles.Float, CultureInfo.InvariantCulture, out var wanted))
            return Math.Abs(actual - wanted) < 0.0005;
        return Canonical(after) == Canonical(target);
    }

    static Dictionary<string, (object? Type, object? Default, object? Min, object? Max)> Entries()
    {
        var entries = new Dictionary<string, (object?, object?, object?, object?)>(StringComparer.Ordinal);
        try
        {
            foreach (var entry in Server.EnumerateConVars())
                if (!string.IsNullOrEmpty(entry.Name))
                    entries[entry.Name] = (entry.Type, entry.DefaultValue, entry.Min, entry.Max);
        }
        catch
        {
        }
        return entries;
    }

    static Dictionary<string, object?> Row((object? Type, object? Default, object? Min, object? Max)? meta, string name)
    {
        return new Dictionary<string, object?>
        {
            ["name"] = name,
            ["type"] = meta?.Type,
            ["default"] = meta?.Default,
            ["min"] = meta?.Min,
            ["max"] = meta?.Max,
        };
    }

    void Apply(string when)
    {
        var entries = Entries();
        var rows = new List<Dictionary<string, object?>>();
        var missing = new List<string>();
        var applied = 0;
        foreach (var (name, value) in Targets)
        {
            entries.TryGetValue(name, out var entry);
            var row = Row(entry, name);
            row["target"] = value;
            var cvar = ConVar.Find(name);
            if (cvar is null)
            {
                row["found"] = false;
                row["matches"] = false;
                missing.Add(name);
                rows.Add(row);
                continue;
            }
            row["found"] = true;
            row["before"] = cvar.GetString();
            row["set"] = cvar.SetString(value);
            var after = cvar.GetString();
            row["after"] = after;
            var matches = Matches(after, value);
            row["matches"] = matches;
            if (matches)
                applied++;
            else
                missing.Add(name);
            rows.Add(row);
        }

        var watched = new List<Dictionary<string, object?>>();
        foreach (var name in Watch)
        {
            entries.TryGetValue(name, out var entry);
            var row = Row(entry, name);
            var cvar = ConVar.Find(name);
            row["found"] = cvar is not null;
            if (cvar is not null)
                row["value"] = cvar.GetString();
            watched.Add(row);
        }

        var payload = new Dictionary<string, object?>
        {
            ["schema"] = "deadlock-classic.nocomeback/2",
            ["at"] = DateTimeOffset.UtcNow.ToString("o"),
            ["when"] = when,
            ["targets"] = Targets.Length,
            ["applied"] = applied,
            ["missing"] = missing,
            ["rows"] = rows,
            ["watch"] = watched,
        };
        var json = JsonSerializer.Serialize(payload);
        Console.WriteLine("nocomeback " + json);
        try
        {
            File.WriteAllText(LogPath(), json + Environment.NewLine);
        }
        catch
        {
        }
    }

    static string LogPath()
    {
        var store = Environment.GetEnvironmentVariable("DEADLOCK_CLASSIC_STORE");
        var root = string.IsNullOrWhiteSpace(store) ? Path.GetTempPath() : store;
        return Path.Combine(root, "nocomeback.log");
    }
}
