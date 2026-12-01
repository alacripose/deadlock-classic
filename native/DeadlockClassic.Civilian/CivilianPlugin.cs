using DeadworksManaged.Api;
using System.Numerics;
using System.Text;
using System.Text.Json;

namespace DeadlockClassic.Civilian;

public sealed class CivilianPlugin : DeadworksPluginBase
{
    public override string Name => "Deadlock Classic Civilian";

    readonly object gate = new();
    readonly object storeGate = new();
    readonly Dictionary<string, (string Text, long At)> lastCaptured = new(StringComparer.OrdinalIgnoreCase);
    bool replaying;
    int captured;
    string lastVia = "none";
    readonly Dictionary<string, Body> bodies = new(StringComparer.OrdinalIgnoreCase);
    readonly Dictionary<int, string> slots = new();
    static readonly string storeRoot = Environment.GetEnvironmentVariable("DEADLOCK_CLASSIC_STORE")
        is { Length: > 0 } configured ? configured : @"Z:\var\lib\deadlock-classic";
    static readonly HashSet<string> actions = new(StringComparer.Ordinal)
    {
        "+forward", "-forward", "+back", "-back", "+left", "-left", "+right", "-right",
        "+jump", "-jump", "+duck", "-duck", "+attack", "-attack", "+attack2", "-attack2",
        "+reload", "-reload", "+use", "-use"
    };

    sealed class Body
    {
        public string Resident = "";
        public Heroes HeroId;
        public int Team;
        public int Slot = -1;
        public int PawnIndex = -1;
        public string Error = "";
        public Vector3? Goal;
        public bool Walking;
    }

    public override void OnLoad(bool isReload)
    {
        lock (gate)
        {
            bodies.Clear();
            slots.Clear();
        }
    }

    public override void OnUnload()
    {
        lock (gate)
        {
            if (bodies.Values.Any(body => body.Walking))
                Bots.SetAiEnabled(true);
            bodies.Clear();
            slots.Clear();
        }
    }

    public override void OnProcessUsercmds(ProcessUsercmdsEvent e)
    {
        if (e.Controller is null)
            return;
        var pawn = e.Controller.GetHeroPawn();
        var brain = pawn?.BotBrain;
        if (pawn is null || brain is null)
            return;
        Body? body;
        lock (gate)
        {
            body = bodies.Values.FirstOrDefault(candidate => candidate.PawnIndex == pawn.EntityIndex);
            if (body is null)
                return;
            if (body.Slot != e.PlayerSlot)
            {
                body.Slot = e.PlayerSlot;
                slots[e.PlayerSlot] = body.Resident;
                try
                {
                    e.Controller.PlayerName = body.Resident;
                }
                catch (Exception error)
                {
                    body.Error = error.Message;
                }
            }
        }
        if (body.Goal is null)
            return;
        foreach (var command in e.Usercmds)
            brain.ApplyMovement(command, body.Goal);
    }

    public override HookResult OnChatMessage(ChatMessage e)
    {
        var text = (e.ChatText ?? "").Trim();
        if (text.Length == 0 || replaying || IsCommand(text))
            return HookResult.Continue;
        Capture(e.Controller, e.SenderSlot, text, e.AllChat, "chat");
        return HookResult.Continue;
    }

    public override HookResult OnClientConCommand(ClientConCommandEvent e)
    {
        var command = (e.Command ?? "").Trim().ToLowerInvariant();
        if (command != "say" && command != "say_team")
            return HookResult.Continue;
        var text = string.Join(" ", e.Args ?? Array.Empty<string>()).Trim();
        if (text.Length == 0 || replaying || IsCommand(text))
            return HookResult.Continue;
        var slot = -1;
        try
        {
            slot = e.Controller?.Slot ?? -1;
        }
        catch
        {
            slot = -1;
        }
        Capture(e.Controller, slot, text, command == "say", "concommand");
        return HookResult.Continue;
    }

    static bool IsCommand(string text)
    {
        return text.StartsWith("/", StringComparison.Ordinal) || text.StartsWith("!", StringComparison.Ordinal);
    }

    void Capture(CCitadelPlayerController? sender, int slot, string text, bool allChat, string via)
    {
        Body[] listeners;
        lock (gate)
            listeners = bodies.Values.ToArray();
        if (listeners.Length == 0)
            return;
        string? sourceName = null;
        var isBot = false;
        if (sender is not null)
        {
            try
            {
                if (!string.IsNullOrWhiteSpace(sender.PlayerName))
                    sourceName = sender.PlayerName;
            }
            catch (Exception error)
            {
                foreach (var body in listeners)
                    body.Error = "chat-name: " + error.Message;
            }
            try
            {
                isBot = sender.GetHeroPawn()?.BotBrain is not null;
            }
            catch
            {
                isBot = false;
            }
            if (slot < 0)
            {
                try
                {
                    slot = sender.Slot;
                }
                catch
                {
                    slot = -1;
                }
            }
        }
        sourceName ??= $"slot{slot}";
        foreach (var body in listeners)
        {
            if (body.Slot >= 0 && body.Slot == slot)
                continue;
            if (string.Equals(sourceName, body.Resident, StringComparison.OrdinalIgnoreCase))
                continue;
            var speaker = isBot ? $"bot:{BotId(sourceName, slot)}" : "player";
            try
            {
                lock (gate)
                {
                    if (lastCaptured.TryGetValue(body.Resident, out var seen)
                        && seen.Text == text && Environment.TickCount64 - seen.At < 3000)
                        return;
                    lastCaptured[body.Resident] = (text, Environment.TickCount64);
                }
                AppendInbox(body, speaker, sourceName, slot, text, allChat, via);
                captured += 1;
                lastVia = via;
                SayAs(body, $"I hear {sourceName}: {text}");
            }
            catch (Exception error)
            {
                body.Error = "chat: " + error.Message;
            }
        }
    }

    void SayAs(Body body, string line)
    {
        var clean = line.Replace('"', '\'').Replace('\r', ' ').Replace('\n', ' ').Trim();
        if (clean.Length == 0)
            return;
        if (body.Slot >= 0)
        {
            bool accepted;
            replaying = true;
            try
            {
                accepted = Server.ExecuteCommandAsPlayer(body.Slot, "say " + clean);
            }
            finally
            {
                replaying = false;
            }
            if (accepted)
                return;
        }
        Chat.PrintToChatAll($"{body.Resident}: {clean}");
    }

    public override void OnGameFrame(bool simulating, bool firstTick, bool lastTick)
    {
        if (!simulating)
            return;
        Body[] active;
        lock (gate)
            active = bodies.Values.ToArray();
        foreach (var body in active)
        {
            if (body.Slot < 0)
                Link(body);
            var pawn = Pawn(body);
            if (pawn is null || body.Goal is null)
                continue;
            if (Vector3.Distance(pawn.Position, body.Goal.Value) <= 64f)
            {
                body.Goal = null;
                body.Walking = false;
            }
            else
            {
                pawn.BotBrain?.MoveTo(body.Goal.Value, false, 64f);
            }
        }
    }

    [Command("civ_spawn", Description = "Spawn a named civilian bot body", ServerOnly = true)]
    public void Spawn(Caller caller, string resident = "civ01", string hero = "viscous", int team = 2)
    {
        var id = Normalise(resident);
        var heroId = Hero(hero);
        if (team != 2 && team != 3)
            throw new CommandException("team must be 2 (Amber) or 3 (Sapphire)");
        lock (gate)
        {
            if (bodies.ContainsKey(id))
                throw new CommandException($"{id} already has a body");
        }
        var anchor = Players.GetAll()
            .Select(controller => controller.GetHeroPawn())
            .FirstOrDefault(pawn => pawn is not null)?.Position ?? Vector3.Zero;
        var position = Nav.GetNearestPoint(anchor, 512f, 0) ?? anchor;
        var pawn = Bots.Add(heroId, team, position, BotDifficulty.Medium, true)
                   ?? throw new CommandException("the server refused the bot body");
        var body = new Body
        {
            Resident = id, HeroId = heroId, Team = team, PawnIndex = pawn.EntityIndex,
        };
        lock (gate)
        {
            bodies[id] = body;
        }
        caller.Reply($"civilian {id} spawned as {heroId} at pawn {body.PawnIndex}");
    }

    [Command("civ_chat", Description = "Report how many in-match chat lines the civilian captured", ServerOnly = true)]
    public void ChatCount(Caller caller)
    {
        caller.Reply($"civilian chat captured={captured} last_via={lastVia} listeners={bodies.Count}");
    }

    [Command("civ_status", Description = "Read a civilian bot body", ServerOnly = true)]
    public void Status(Caller caller, string resident = "civ01")
    {
        var id = Normalise(resident);
        Body body;
        lock (gate)
        {
            if (!bodies.TryGetValue(id, out var found))
                throw new CommandException($"{id} has no body");
            body = found;
        }
        var pawn = Pawn(body);
        if (pawn is null)
        {
            caller.Reply($"civilian {id} slot={body.Slot} hero={body.HeroId} pawn=pending error={(body.Error.Length == 0 ? "none" : body.Error)}");
            return;
        }
        var goal = body.Goal is null ? "none" : $"{body.Goal.Value.X:0.#},{body.Goal.Value.Y:0.#},{body.Goal.Value.Z:0.#}";
        caller.Reply($"civilian {id} slot={body.Slot} hero={body.HeroId} pawn={pawn.Position.X:0.#},{pawn.Position.Y:0.#},{pawn.Position.Z:0.#} health={pawn.GetMaxHealth():0.#} goal={goal} brain={(pawn.BotBrain is null ? "none" : "present")} error={(body.Error.Length == 0 ? "none" : body.Error)}");
    }

    [Command("civ_move", Description = "Move a civilian bot body towards a point", ServerOnly = true)]
    public void Move(Caller caller, string resident, float x, float y, float z)
    {
        var body = Require(resident);
        var pawn = Pawn(body)
                   ?? throw new CommandException("the body has no pawn yet");
        var goal = Nav.GetNearestPoint(new Vector3(x, y, z), 512f, 0)
                   ?? throw new CommandException("no navmesh point near the goal");
        Bots.SetAiEnabled(true);
        var brain = pawn.BotBrain
                    ?? throw new CommandException("the body has no bot brain");
        brain.MoveTo(goal, false, 64f);
        body.Goal = goal;
        body.Walking = true;
        caller.Reply($"civilian {body.Resident} moving to {goal.X:0.#},{goal.Y:0.#},{goal.Z:0.#}");
    }

    [Command("civ_stop", Description = "Stop a civilian bot body", ServerOnly = true)]
    public void Stop(Caller caller, string resident)
    {
        var body = Require(resident);
        Bots.SetAiEnabled(false);
        body.Goal = null;
        body.Walking = false;
        caller.Reply($"civilian {body.Resident} stopped");
    }

    [Command("civ_action", Description = "Send one movement or combat input to a civilian body", ServerOnly = true)]
    public void Action(Caller caller, string resident, string action)
    {
        var body = Require(resident);
        if (body.Slot < 0)
            throw new CommandException("the body has no controller yet");
        if (!actions.Contains(action))
            throw new CommandException($"unsupported input {action}");
        var accepted = Server.ExecuteCommandAsPlayer(body.Slot, action);
        caller.Reply($"civilian {body.Resident} input={action} accepted={accepted}");
    }

    [Command("civ_say", Description = "Send a chat line as a civilian", ServerOnly = true)]
    public void Say(Caller caller, string resident, string text)
    {
        var body = Require(resident);
        var line = (text ?? "").Trim();
        if (line.Length == 0 || line.Length > 500)
            throw new CommandException("chat text must be 1 to 500 characters");
        SayAs(body, line);
        caller.Reply($"civilian {body.Resident} said {line} slot={body.Slot}");
    }

    [Command("civ_ai", Description = "Enable or disable practice bot AI for the match", ServerOnly = true)]
    public void Ai(Caller caller, bool enabled)
    {
        if (!Bots.SetAiEnabled(enabled))
            throw new CommandException("no map is loaded");
        if (enabled)
            lock (gate)
                foreach (var body in bodies.Values)
                {
                    body.Goal = null;
                    body.Walking = false;
                }
        caller.Reply($"practice bot AI {(enabled ? "enabled" : "disabled")}");
    }

    [Command("civ_kick", Description = "Remove a civilian bot body", ServerOnly = true)]
    public void Kick(Caller caller, string resident)
    {
        var body = Require(resident);
        var controller = body.Slot < 0 ? null : Players.FromSlot(body.Slot);
        if (controller is not null)
            controller.RemoveWithPawns();
        else
            Pawn(body)?.Remove();
        lock (gate)
        {
            bodies.Remove(body.Resident);
            if (body.Slot >= 0)
                slots.Remove(body.Slot);
        }
        caller.Reply($"civilian {body.Resident} removed");
    }

    [Command("civ_list", Description = "List civilian bot bodies", ServerOnly = true)]
    public void List(Caller caller)
    {
        string[] residents;
        lock (gate)
            residents = bodies.Keys.OrderBy(name => name).ToArray();
        caller.Reply(residents.Length == 0 ? "no civilian bodies" : string.Join(", ", residents));
    }

    void Link(Body body)
    {
        var controller = Players.GetAllControllers()
            .FirstOrDefault(candidate => candidate.GetHeroPawn()?.EntityIndex == body.PawnIndex);
        if (controller is null)
        {
            controller = Players.GetAllControllers()
                .FirstOrDefault(candidate => !slots.ContainsKey(candidate.Slot)
                    && candidate.PlayerName.StartsWith("Bot", StringComparison.Ordinal));
            if (controller is null)
                return;
        }
        body.Slot = controller.Slot;
        lock (gate)
            slots[body.Slot] = body.Resident;
        try
        {
            controller.PlayerName = body.Resident;
        }
        catch (Exception error)
        {
            body.Error = error.Message;
        }
    }

    void AppendInbox(Body body, string speaker, string sourceName, int slot, string text, bool allChat, string via)
    {
        var folder = Path.Combine(storeRoot, "residents", body.Resident);
        var path = Path.Combine(folder, "chat-inbox.jsonl");
        var row = new Dictionary<string, object?>
        {
            ["schema"] = "deadlock-classic.chat-inbox/1",
            ["at"] = DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'"),
            ["resident_id"] = body.Resident,
            ["speaker"] = speaker,
            ["source_name"] = sourceName,
            ["slot"] = slot,
            ["all_chat"] = allChat,
            ["text"] = text,
            ["via"] = via,
            ["match_id"] = Environment.GetEnvironmentVariable("DEADLOCK_CLASSIC_MATCH"),
        };
        lock (storeGate)
        {
            Directory.CreateDirectory(folder);
            File.AppendAllText(path, JsonSerializer.Serialize(row) + "\n", new UTF8Encoding(false));
        }
    }

    static string BotId(string name, int slot)
    {
        var cleaned = new string(name.ToLowerInvariant()
            .Where(ch => char.IsAsciiLetterOrDigit(ch) || ch == '_' || ch == '-').ToArray());
        return cleaned.Length >= 1 ? cleaned : $"slot{slot}";
    }

    CCitadelPlayerPawn? Pawn(Body body)
    {
        return Bots.Brains
            .Select(brain => brain.Pawn)
            .FirstOrDefault(pawn => pawn is not null && pawn.EntityIndex == body.PawnIndex);
    }

    Body Require(string resident)
    {
        var id = Normalise(resident);
        lock (gate)
        {
            if (bodies.TryGetValue(id, out var body))
                return body;
        }
        throw new CommandException($"{id} has no body");
    }

    static string Normalise(string resident)
    {
        var id = (resident ?? "").Trim().ToLowerInvariant();
        if (id.Length < 2 || id.Length > 32
            || !id.All(ch => char.IsAsciiLetterOrDigit(ch) || ch == '_' || ch == '-')
            || !char.IsAsciiLetterOrDigit(id[0]))
            throw new CommandException("resident must be a 2-32 character id");
        return id;
    }

    static Heroes Hero(string hero)
    {
        if (!Enum.TryParse<Heroes>(hero, true, out var parsed) || !Enum.IsDefined(parsed))
            throw new CommandException($"unknown hero {hero}");
        return parsed;
    }
}
