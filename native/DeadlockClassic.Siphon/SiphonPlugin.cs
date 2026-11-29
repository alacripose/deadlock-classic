using DeadworksManaged.Api;
using DeadworksManaged.Game;
using SchemaEntity = DeadworksManaged.Game.Schema.CBaseEntity;
using SchemaSiphon = DeadworksManaged.Game.Schema.CCitadel_WeaponUpgrade_SiphonBullets;

namespace DeadlockClassic.Siphon;

public sealed class SiphonPlugin : DeadworksPluginBase
{
    const string CurrentItem = "upgrade_weapon_siphon_bullets";
    const string LegacyItem = "upgrade_siphon_bullets";
    const int StealPerHit = 40;
    const int MaxStacks = 99;
    const int StealDuration = 12;
    const int StealPerKill = 1;
    const int LostPerDeath = 2;
    const double ProcInterval = 1.0;

    readonly Dictionary<int, PlayerState> states = new();
    readonly object gate = new();

    public override string Name => "Deadlock Classic Siphon";

    sealed class PlayerState
    {
        public int Permanent;
        public int AppliedPermanent;
        public double NextProc;
        public readonly Dictionary<int, TempLink> Links = new();
    }

    sealed class TempLink
    {
        public int VictimSlot;
        public int Stacks;
        public long Generation;
    }

    public override void OnLoad(bool isReload)
    {
        lock (gate) states.Clear();
    }

    public override void OnUnload()
    {
        lock (gate) states.Clear();
    }

    public override HookResult OnAddModifier(AddModifierEvent e)
    {
        var name = e.ModifierVData?.Name;
        if (name != null && name.Contains("siphon_bullets_watcher", StringComparison.OrdinalIgnoreCase))
            return HookResult.Stop;
        return HookResult.Continue;
    }

    public override HookResult OnTakeDamage(TakeDamageEvent e)
    {
        if (e.Entity is not CCitadelPlayerPawn victim)
            return HookResult.Continue;
        var attacker = DamageAttacker(e.Info);
        if (attacker == null || attacker == victim || !attacker.IsAlive || !victim.IsAlive)
            return HookResult.Continue;
        if (e.Info.CitadelDamageType != ECitadelDamageType.Bullet)
            return HookResult.Continue;
        var item = SiphonItem(attacker);
        if (item == null)
            return HookResult.Continue;

        var now = GlobalVars.CurTime;
        var attackerSlot = Slot(attacker);
        var victimSlot = Slot(victim);
        if (attackerSlot < 0 || victimSlot < 0)
            return HookResult.Continue;

        lock (gate)
        {
            if (!states.TryGetValue(attackerSlot, out var state))
            {
                state = new PlayerState();
                states[attackerSlot] = state;
            }
            if (now < state.NextProc)
                return HookResult.Continue;
            state.NextProc = now + ProcInterval;

            if (!state.Links.TryGetValue(victimSlot, out var link))
            {
                link = new TempLink { VictimSlot = victimSlot };
                state.Links[victimSlot] = link;
            }
            if (link.Stacks >= MaxStacks)
                return HookResult.Continue;

            link.Stacks++;
            link.Generation++;
            var generation = link.Generation;

            AdjustMax(attacker, StealPerHit);
            AdjustMax(victim, -StealPerHit);
            SetItemStacks(item, state.Permanent);

            Timer.Once(StealDuration.Seconds(), () => Expire(attackerSlot, victimSlot, generation));
        }
        return HookResult.Continue;
    }

    [GameEventHandler("player_death")]
    public HookResult OnPlayerDeath(PlayerDeathEvent e)
    {
        var victim = e.UseridController?.GetHeroPawn();
        var attacker = e.AttackerController?.GetHeroPawn();
        var victimSlot = e.UseridController?.Slot ?? -1;
        var attackerSlot = e.AttackerController?.Slot ?? -1;

        if (victimSlot < 0)
            return HookResult.Continue;

        lock (gate)
        {
            if (attacker != null && attackerSlot >= 0 && states.TryGetValue(attackerSlot, out var killer))
            {
                if (killer.Links.TryGetValue(victimSlot, out var link) && link.Stacks > 0)
                {
                    link.Stacks--;
                    if (link.Stacks == 0)
                        killer.Links.Remove(victimSlot);
                    else
                        link.Generation++;

                    AdjustMax(attacker, -StealPerHit);
                    killer.Permanent = Math.Min(MaxStacks, killer.Permanent + StealPerKill);
                    AdjustPermanent(attacker, killer);
                    var item = SiphonItem(attacker);
                    if (item != null)
                        SetItemStacks(item, killer.Permanent);
                }
            }

            if (states.TryGetValue(victimSlot, out var dead))
            {
                foreach (var link in dead.Links.Values)
                {
                    var other = PawnBySlot(link.VictimSlot);
                    if (other != null)
                        AdjustMax(other, StealPerHit * link.Stacks);
                }
                dead.Links.Clear();
                dead.Permanent = Math.Max(0, dead.Permanent - LostPerDeath);
                dead.AppliedPermanent = 0;
                dead.NextProc = 0;
                var item = victim != null ? SiphonItem(victim) : null;
                if (item != null)
                    SetItemStacks(item, dead.Permanent);
            }
        }
        return HookResult.Continue;
    }

    [GameEventHandler("player_respawned")]
    public HookResult OnPlayerRespawned(PlayerRespawnedEvent e)
    {
        var pawn = e.Userid?.As<CCitadelPlayerPawn>();
        if (pawn == null)
            return HookResult.Continue;
        var slot = Slot(pawn);
        if (slot < 0)
            return HookResult.Continue;

        lock (gate)
        {
            if (!states.TryGetValue(slot, out var state))
                return HookResult.Continue;
            state.AppliedPermanent = 0;
            state.Links.Clear();
            state.NextProc = 0;
            AdjustPermanent(pawn, state);
            var item = SiphonItem(pawn);
            if (item != null)
                SetItemStacks(item, state.Permanent);
        }
        return HookResult.Continue;
    }

    void Expire(int attackerSlot, int victimSlot, long generation)
    {
        lock (gate)
        {
            if (!states.TryGetValue(attackerSlot, out var state))
                return;
            if (!state.Links.TryGetValue(victimSlot, out var link) || link.Generation != generation || link.Stacks <= 0)
                return;
            var stacks = link.Stacks;
            state.Links.Remove(victimSlot);
            var attacker = PawnBySlot(attackerSlot);
            var victim = PawnBySlot(victimSlot);
            if (attacker != null)
                AdjustMax(attacker, -StealPerHit * stacks);
            if (victim != null)
                AdjustMax(victim, StealPerHit * stacks);
        }
    }

    void AdjustPermanent(CCitadelPlayerPawn pawn, PlayerState state)
    {
        var desired = StealPerHit * state.Permanent;
        var delta = desired - state.AppliedPermanent;
        if (delta == 0)
            return;
        AdjustMax(pawn, delta);
        state.AppliedPermanent = desired;
    }

    static void AdjustMax(CCitadelPlayerPawn pawn, int delta)
    {
        if (delta == 0)
            return;
        var schema = pawn.AsSchema<SchemaEntity>();
        var oldMax = schema.m_iMaxHealth;
        var newMax = Math.Max(1, oldMax + delta);
        var actual = newMax - oldMax;
        schema.m_iMaxHealth = newMax;
        schema.m_iHealth = Math.Clamp(schema.m_iHealth + actual, 1, newMax);
    }

    static CCitadelPlayerPawn? PawnBySlot(int slot)
    {
        foreach (var controller in Players.GetAll())
            if (controller.Slot == slot)
                return controller.GetHeroPawn();
        return null;
    }

    static int Slot(CCitadelPlayerPawn pawn) => pawn.Controller?.Slot ?? -1;

    static CCitadelPlayerPawn? DamageAttacker(CTakeDamageInfo info)
    {
        var entity = info.Attacker;
        if (entity is CCitad
