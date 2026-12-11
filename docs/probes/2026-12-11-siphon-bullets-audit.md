# 2026-12-11 Siphon bullets server plugin audit

The owner asked for an audit of how the siphon bullets server side plugin works.
This document is the audit.
It reads the plugin source in this repository, the host API record in `artifacts/backup`, and the
local 2024 item reference in `artifacts/reference`.
It runs the build once.
It states what the code does, what it leaves undone, and what no evidence here settles.

## What the plugin is made of

| File | Bytes | Lines | SHA-256 | Tracked |
|---|---:|---:|---|---|
| `native/DeadlockClassic.Siphon/SiphonPlugin.cs` | 8,327 | 239 | `fe655c3f4b983c86dcfebf3455173de4414d379019d0b1d2e289951080386694` | yes, from `90e14a6` |
| `native/DeadlockClassic.Siphon/DeadlockClassic.Siphon.csproj` | 709 | 19 | `8af6ab97dc4f11c6842915ada8ab697b077f2dbf3171d3cd31267e6098916b96` | yes, from `90e14a6` |

Both files arrived in commit `90e14a6` on 2026-11-29.
No other file belongs to the plugin.
No solution file, build script, test, hook, tool or document in this repository names it.

The project file targets `net10.0` and references two host assemblies:

```xml
<Reference Include="DeadworksManaged.Api">
  <HintPath>$(DeadworksManagedDir)/DeadworksManaged.Api.dll</HintPath>
```

```xml
<Reference Include="DeadworksManaged.Game">
  <HintPath>$(DeadworksManagedDir)/DeadworksManaged.Game.dll</HintPath>
```

`DeadworksManagedDir` is a build property with no default.
A clone that does not pass it cannot resolve either reference.

### The server half and the client half

The repository holds one half only.
The server half is `SiphonPlugin.cs`. It runs inside the Deadworks managed host on the server,
because every hook it overrides is a server hook.

There is no client half in this repository.
The client surface is the game's own item definition, which this plugin does not ship and does
not edit.
That definition is present in the local 2024 reference as
`artifacts/reference/2024/scripts/abilities.vdata`, item `upgrade_siphon_bullets` at line 133311.
It is a tier 4 weapon item, activation passive:

```
133612		m_eAbilityActivation = "CITADEL_ABILITY_ACTIVATION_PASSIVE"
133618		m_iItemTier = "EModTier_4"
```

The reference file is untracked. `artifacts/` is ignored by `.gitignore`.
Its item block carries the engine's own modifiers, `modifier_siphon_bullets` at 133669 and
`modifier_siphon_bullets_watcher` at 133680, with their health gain and health loss subclasses.

The boundary sits between the networked schema fields and the engine VData.
The plugin writes schema fields. The item's VData and its modifiers stay the engine's.
The plugin's only reach into that VData is one hook that refuses to add a modifier by name.

### The source file is cut off

`SiphonPlugin.cs` stops in the middle of an expression. Line 239 is the last line and it is not
closed:

```
236	    static CCitadelPlayerPawn? DamageAttacker(CTakeDamageInfo info)
237	    {
238	        var entity = info.Attacker;
239	        if (entity is CCitad
```

`tail -c 200` of the file ends `if (entity is CCitad\r\n`. There is no closing brace, no end of
`DamageAttacker`, and no body for `SiphonItem` or `SetItemStacks`.
`git show 90e14a6:native/DeadlockClassic.Siphon/SiphonPlugin.cs` holds the same 239 lines, so the
truncation is the commit, not a later edit.

The build fails because of it. This is the run:

```sh
cd native/DeadlockClassic.Siphon
dotnet build DeadlockClassic.Siphon.csproj \
  -p:DeadworksManagedDir="F:\Documents\deadlock-classic\artifacts\backup\deadworks-v0.6.2\managed"
```

| Result | Value |
|---|---|
| Outcome | `Build FAILED` |
| Errors | 4, all at `SiphonPlugin.cs(239,29)` |
| Codes | `CS1026: ) expected`, `CS1733: Expected expression`, `CS1002: ; expected`, `CS1513: } expected` |
| Warnings | 0 |
| DLL produced | none, `obj/Debug/net10.0/ref` and `refint` are empty |

So no built siphon plugin exists from this source.
The audit below traces every path the surviving text carries.
Two calls in that text, `SiphonItem` and `SetItemStacks`, have no body anywhere, so their effect
is stated as intent and not as behaviour.

## One bullet, from the shot to the siphon

The player's shot is not in this repository.
The engine resolves the bullet and applies its damage on the server, then calls the hooks below.
The trace starts at that call.

| Step | Site | Code | What happens |
|---:|---|---|---|
| 1 | `SiphonPlugin.cs:39` | `public override void OnLoad(bool isReload)` | the plugin loads and clears its state table |
| 2 | `SiphonPlugin.cs:57` | `public override HookResult OnTakeDamage(TakeDamageEvent e)` | the entry point for every damage event on the server |
| 3 | `SiphonPlugin.cs:59` | `if (e.Entity is not CCitadelPlayerPawn victim)` | only a hero pawn victim continues |
| 4 | `SiphonPlugin.cs:61` | `var attacker = DamageAttacker(e.Info);` | the attacker entity, from a helper that is cut off |
| 5 | `SiphonPlugin.cs:62` | `if (attacker == null \|\| attacker == victim \|\| !attacker.IsAlive \|\| !victim.IsAlive)` | self damage, dead attacker and dead victim stop here |
| 6 | `SiphonPlugin.cs:64` | `if (e.Info.CitadelDamageType != ECitadelDamageType.Bullet)` | only bullet damage procs the item |
| 7 | `SiphonPlugin.cs:66` | `var item = SiphonItem(attacker);` | the attacker's siphon item, from a helper with no body |
| 8 | `SiphonPlugin.cs:71` | `var attackerSlot = Slot(attacker);` | the player is keyed by controller slot, not by identity |
| 9 | `SiphonPlugin.cs:83` | `if (now < state.NextProc) return HookResult.Continue;` | one proc per attacker per second |
| 10 | `SiphonPlugin.cs:95` | `link.Stacks++; link.Generation++;` | one stack on the attacker to victim link, and one new generation |
| 11 | `SiphonPlugin.cs:99` | `AdjustMax(attacker, StealPerHit); AdjustMax(victim, -StealPerHit);` | 40 maximum health from the victim to the attacker |
| 12 | `SiphonPlugin.cs:101` | `SetItemStacks(item, state.Permanent);` | the item's stack field is written, by a helper with no body |
| 13 | `SiphonPlugin.cs:103` | `Timer.Once(StealDuration.Seconds(), () => Expire(attackerSlot, victimSlot, generation));` | a 12 second expiry is scheduled for this generation |
| 14 | `SiphonPlugin.cs:185` | `void Expire(int attackerSlot, int victimSlot, long generation)` | the expiry returns the stolen health when the generation still matches |

### The data structure that carries the bullet

There is no bullet object.
The hook sees a damage event and keeps one record per attacker slot:

```
19	    readonly Dictionary<int, PlayerState> states = new();
```

```
24	    sealed class PlayerState
26	        public int Permanent;
27	        public int AppliedPermanent;
28	        public double NextProc;
29	        public readonly Dictionary<int, TempLink> Links = new();
```

```
32	    sealed class TempLink
34	        public int VictimSlot;
35	        public int Stacks;
36	        public long Generation;
```

`Permanent` is the stack count the item keeps.
`AppliedPermanent` is how much maximum health has been given for it.
`Links` holds one temporary steal per victim slot, with a generation counter so a stale expiry
timer cannot undo a newer steal.

### The damage path

The plugin never changes the damage.
It returns `HookResult.Continue` on every path, including the siphon path at line 105.
Its effect is a maximum health move after the damage event:

```
214	    static void AdjustMax(CCitadelPlayerPawn pawn, int delta)
218	        var schema = pawn.AsSchema<SchemaEntity>();
219	        var oldMax = schema.m_iMaxHealth;
220	        var newMax = Math.Max(1, oldMax + delta);
221	        var actual = newMax - oldMax;
222	        schema.m_iMaxHealth = newMax;
223	        schema.m_iHealth = Math.Clamp(schema.m_iHealth + actual, 1, newMax);
```

Both fields are networked schema fields of `CBaseEntity`.
`DeadworksManaged.Game.xml:53387` and `:53393` say so for `m_iHealth` and `m_iMaxHealth`, each
with `Networked: a write is sent to clients`.

### The siphon computation

There is no lifesteal computation.
The plugin does not read the damage amount, and it does not read the item's values.
The steal is a flat constant:

```
12	    const int StealPerHit = 40;
```

Every proc moves 40 maximum health, whatever the bullet did.
The 2024 item's own numbers sit beside that constant and are unused:

| VData key | Line in `abilities.vdata` | 2024 value | Plugin value |
|---|---:|---|---|
| `StealPerHit` | 133442 | `1` | not read, the constant `40` is used |
| `MaxStacks` | 133446 | `99` | `99`, line 13 |
| `StealDuration` | 133450 | `12` | `12`, line 14 |
| `ProcCooldown` | 133461 | `1.0` | `1.0`, line 17 |
| `HealthSteal` | 133480 | `40` | not read, the constant `40` is used |

The constant named `StealPerHit` has the value of the item's `HealthSteal`, not the item's
`StealPerHit`. That is a naming mismatch, recorded here as a fact about the text.

### Where the result is written back

Three places write state back.

1. The pawn fields, through `AdjustMax` at lines 99 and 100, with the clamp at 220 and 223.
2. The item stack field, through `SetItemStacks` at lines 101, 136, 154 and 180. That method has
   no body in this file and no match in the host API record. The schema field it would carry is
   `CCitadel_WeaponUpgrade_SiphonBullets.m_iStacks`, which `DeadworksManaged.Game.xml:87174`
   describes as `int32. Networked: a write is sent to clients.`
3. The plugin's own `states` table, at lines 78 to 97, 121 to 155 and 172 to 176.

### The permanent half

The permanent stack follows kills and deaths.

On a kill, for the killer and the victim only:

```
125	                    link.Stacks--;
131	                    AdjustMax(attacker, -StealPerHit);
132	                    killer.Permanent = Math.Min(MaxStacks, killer.Permanent + StealPerKill);
133	                    AdjustPermanent(attacker, killer);
```

On a death, for every temporary steal the dead player was holding:

```
144	                    var other = PawnBySlot(link.VictimSlot);
146	                        AdjustMax(other, StealPerHit * link.Stacks);
148	                dead.Links.Clear();
149	                dead.Permanent = Math.Max(0, dead.Permanent - LostPerDeath);
```

So a death costs 2 permanent stacks and returns every stolen temporary stack to its owner.
`AdjustPermanent` at 204 brings the pawn to `StealPerHit * Permanent` and records what it applied:

```
206	        var desired = StealPerHit * state.Permanent;
207	        var delta = desired - state.AppliedPermanent;
210	        AdjustMax(pawn, delta);
211	        state.AppliedPermanent = desired;
```

`OnPlayerRespawned` at 160 resets `AppliedPermanent` to zero, clears the links, then re-applies
the permanent amount to the new pawn:

```
174	            state.AppliedPermanent = 0;
177	            AdjustPermanent(pawn, state);
```

### The engine's own modifier is blocked

```
49	    public override HookResult OnAddModifier(AddModifierEvent e)
51	        var name = e.ModifierVData?.Name;
52	        if (name != null && name.Contains("siphon_bullets_watcher", StringComparison.OrdinalIgnoreCase))
53	            return HookResult.Stop;
```

`DeadworksManaged.Api.xml:3111` states what `Stop` means here: `Return Stop to block the modifier
from being applied.`
The plugin therefore refuses the engine's own siphon watcher, and keeps its own accounting
instead. The item's other modifiers are not refused.

## Hooks, events, commands and keys

| Surface | Site | Kind | What it does | Documented |
|---|---|---|---|---|
| `OnLoad(bool isReload)` | `SiphonPlugin.cs:39` | base override | clears `states` | host API only, `Api.xml:681` |
| `OnUnload()` | `SiphonPlugin.cs:44` | base override | clears `states` | host API only, `Api.xml:684` |
| `OnAddModifier` | `SiphonPlugin.cs:49` | base override | refuses a modifier whose VData name contains `siphon_bullets_watcher` | host API only, `Api.xml:753`, `:3111`, `:2276` |
| `OnTakeDamage` | `SiphonPlugin.cs:57` | base override | the proc path | host API only, `Api.xml:702`, `:3021` |
| `player_death` | `SiphonPlugin.cs:108` | game event | permanent stacks, link payout, death penalty | host API only, `Api.xml:2678` |
| `player_respawned` | `SiphonPlugin.cs:160` | game event | re-applies permanent health to the new pawn | host API only, `Api.xml:2678` |
| no console command | none | command | the plugin registers no `[Command]` method | not applicable |
| no configuration key | none | config | no convar, no environment variable, no file is read | not applicable |
| `upgrade_weapon_siphon_bullets` | `SiphonPlugin.cs:10` | item key | declared, never used in the surviving text | local VData only, `abilities.vdata:133311` |
| `upgrade_siphon_bullets` | `SiphonPlugin.cs:11` | item key | declared, never used in the surviving text | local VData only, `abilities.vdata:133311` |

`Api.xml` means `artifacts/backup/deadworks-v0.6.2/managed/DeadworksManaged.Api.xml`.
The v0.6.6 host is the build the pack inventory records. The API record in the repository is v0.6.2.
A member absent from that record is not proof of absence from v0.6.6.

The project's own documents name none of these.
`docs/STATUS.md`, `README.md`, `AGENTS.md`, `docs/PAYLOAD.md` and `docs/CSDK13.md` have no siphon
row. `git log --all -i --grep=siphon` returns nothing. The plugin is undocumented in the prose
ledger and in the automated ledger.

## Server authority and client trust

Every hook in the table is a server-side override in a server host.
No code in this repository runs on a client.
The plugin reads no client message, no usercmd and no client-supplied number.

The security-relevant part is identity.
The plugin identifies a player by controller slot, and it never clears that slot's state:

```
19	    readonly Dictionary<int, PlayerState> states = new();
71	        var attackerSlot = Slot(attacker);
```

```
234	    static int Slot(CCitadelPlayerPawn pawn) => pawn.Controller?.Slot ?? -1;
```

The base class offers `OnClientDisconnect` and `OnClientDisconnecting`
(`Api.xml:723`, `Api.xml:726`). The plugin overrides neither.
Nothing in the file runs when a player leaves.

The consequence is visible in the code that runs later:

```
226	    static CCitadelPlayerPawn? PawnBySlot(int slot)
228	        foreach (var controller in Players.GetAll())
229	            if (controller.Slot == slot)
230	                return controller.GetHeroPawn();
```

`PawnBySlot` resolves a slot to whichever pawn holds it at that moment.
The expiry timer at line 103 carries a slot number, not an entity handle.
A different player who takes that slot within 12 seconds is the pawn the expiry writes to.

The same table carries permanent stacks.
A new player in a used slot inherits `Permanent` and any live `Links` from the player before.

This is the trust finding: the plugin trusts the slot to mean one person for the whole session.
The host gives no such guarantee, and the plugin asks for no identity.

## Failure modes

| Failure | Handled | Evidence |
|---|---|---|
| Bad configuration value | not applicable, no configuration exists | the constants at `SiphonPlugin.cs:10-17` are compiled in |
| Missing dependency at build | refused by the build, not by the plugin | `.csproj:11-16` need `$(DeadworksManagedDir)` |
| Missing dependency at run | unhandled | no host-version check, no VData check, no startup record |
| Nil attacker | handled | `SiphonPlugin.cs:62` |
| Nil victim pawn | handled | `SiphonPlugin.cs:59` |
| Nil item | handled | `SiphonPlugin.cs:67` and `:134-136` |
| Nil pawn at expiry | handled by skipping the write | `SiphonPlugin.cs:197-200` |
| Steal larger than the victim's health | handled by the clamp | `SiphonPlugin.cs:220-223`, the victim stops at 1 maximum health and the attacker gains only the real delta |
| Rate limit, one proc per second | handled | `SiphonPlugin.cs:83-85` |
| Stack cap, 99 per attacker to victim | handled | `SiphonPlugin.cs:92-93` |
| More than 99 permanent stacks | handled | `SiphonPlugin.cs:132` |
| Packet loss | no network code in the plugin | schema writes are networked, `Game.xml:53387`, `:53393`, `:87174`, so the engine's delta system owns the resend. Not measured here |
| Attacker disconnects mid-effect | unhandled | no disconnect hook. The expiry skips a null attacker and the link is removed, so the stolen health is never returned |
| Victim disconnects mid-effect | unhandled | the link survives, the victim's pawn is gone, and the next player in the slot can be credited by `PawnBySlot` |
| Player leaves and a new player takes the slot | unhandled | `states` is keyed by slot and cleared only at `OnLoad` and `OnUnload` |
| Two procs race on one link | guarded by one lock | `SiphonPlugin.cs:76`, `:119`, `:170`, `:187` |
| Source is incomplete | refused by the compiler | `dotnet build`, 4 errors at `SiphonPlugin.cs(239,29)` |

The disconnect rows are the ones to act on.
A handler on `OnClientDisconnect` that drops `states[slot]` and returns that slot's stolen health
would close the first three.
Nothing in the file does that.

## What could not be established

1. Whether a complete copy of this plugin exists anywhere. There is no DLL in the tree, no build
   record, no log and no document. The Debian host was not read in this pass.
   What would establish it: a listing of `managed/plugins` on the Windows install and on the
   Debian server at
   `/srv/packages/deadlock-win/Deadlock/game/bin/win64/managed/plugins`, each with a SHA-256,
   taken as a signed devkit act with a receipt.
2. Whether the surviving text compiles once the missing tail is written. `dotnet build` stops at
   the four syntax errors. `SiphonItem`, `SetItemStacks`, `AsSchema`, `IsAlive`, `Controller` and
   `ModifierVData.Name` have no match in the v0.6.2 API record. Some may exist without a doc
   comment. What would establish it: the same build with a complete file, and a run of the v0.6.6
   host.
3. Whether the engine applies `modifier_siphon_bullets_watcher` in this build, and what its
   absence does to the item's own buff. No run exists.
   What would establish it: one server start with the plugin built and loaded, and the modifier
   list of a pawn that bought the item.
4. Whether the health movement lands on the client HUD. The fields are networked by the API
   record. No client was observed.
   What would establish it: a played shot with the client visible and its console captured.
5. Any timing behaviour of `Timer.Once` against a disconnect. No run exists.
6. Whether this plugin is wanted at all. Nothing in the project's registers asks for it. This
   document records the code, not a decision.

## What was measured

| Act | Result |
|---|---|
| `wc -lc` on both files | 239 lines and 8,327 bytes, 19 lines and 709 bytes |
| `sha256sum` on both files | `fe655c3f...8694`, `8af6ab97...6b96` |
| `git log --all --oneline -- native/DeadlockClassic.Siphon` | one commit, `90e14a6` |
| `git show 90e14a6:native/.../SiphonPlugin.cs` | 239 lines, 8,088 bytes with LF, same cut at line 239 |
| `find native/DeadlockClassic.Siphon/bin` | no file. `obj/Debug/net10.0/ref` and `refint` are empty |
| `dotnet build` with `DeadworksManagedDir` set | `Build FAILED`, 4 errors at `SiphonPlugin.cs(239,29)` |
| `code_search -i siphon` over the repository | 13 matches, all inside the two plugin files |
| `git log --all -i --grep=siphon` | no commit message names it |
| `ls tests` | 23 test modules, none names the plugin |
| `.github/workflows/ci.yml` | two jobs, `pack` and `test`. No `dotnet` step. The C# is never built in CI |
| `.github/workflows/release.yml` | builds `classic.cli package tool` only. The plugin is not released |
| `.githooks/pre-commit` | unittest, `tools/prose_gate.py`, `tools/landing.py --check`. No native build |

## Order of the work

The plugin is real enough to read and trace, and it is not real enough to run.
The text states a clear design: a flat 40 maximum health steal per bullet proc, one proc per
second, 12 second return, one permanent stack per kill, two lost per death, 99 as the cap.
That design is in the constants. The two calls that would make it act, `SiphonItem` and
`SetItemStacks`, are absent.

The next act is not this document. It is the ticket that carries the decisions: whether the
plugin gets its missing tail, whether it learns player identity instead of slot, and whether the
build runs in CI. Each of those is a change to source, and each needs its own run.
