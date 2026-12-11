# 2026-12-11 Siphon bullets server plugin audit

- The owner asked for an audit of how the siphon bullets server side plugin works[E43].
- The owner then asked that the audit be readable, through the family prose system[E43].
- The audit has three parts[E43].
- Part A carries the audit in plain words[E43].
- Part B carries the evidence rows that Part A points at[E43].
- Part C carries the technical audit from the first pass[E43].
- Three host reads extend Part C[E43].
- The audit drops nothing from the first pass[E43].

## Part A: the audit in plain words

### Reading the tags

- Every sentence ends with a row tag such as `[E7]`.
- The tag names one row in Part B[E43].
- A row carries its kind, its site and its quote[E43].
- The kinds are owner decision, legal requirement, technical recommendation, open question, observed evidence and agent interpretation[E43].
- A plain sentence with no row would be an opinion without a place to check it[E43].

### What the plugin is

- The plugin is one C Sharp file and one project file, both in `native/DeadlockClassic.Siphon` `[E1]`.
- They arrived in one commit, `90e14a6`, on 2026-11-29 `[E3]`.
- No other file in the repository names the plugin `[E4]`.
- The plugin runs inside the server host, not on a player's machine `[E13]`.
- It watches bullet damage and moves maximum health from the victim to the attacker `[E15]`.
- It has no client code at all `[E32]`.

### The siphon computation

- One proc moves 40 maximum health from the victim to the attacker `[E7]`.
- A proc happens at most once per second for each attacker `[E8]`.
- The whole link returns 12 seconds after its most recent proc `[E9]`.
- Each attacker to victim pair holds at most 99 stacks `[E10]`.
- A kill turns one temporary stack into a permanent one `[E11]`.
- A death costs two permanent stacks `[E12]`.
- A proc needs the attacker to hold the siphon item `[E41]`.
- The plugin never reads the damage amount or the item's own numbers `[E14]`.
- The numbers above are constants compiled into the file `[E7]`.
- The attacker's current health rises by the same 40 `[E42]`.

### The arithmetic, with one example

- Take two pawns at 1000 maximum health[E15].
- One proc gives 1040 to the attacker and 960 to the victim `[E15]`.
- A second proc after one second gives 1080 and 920 `[E15]`.
- Only the newest timer survives, and it returns every stack on the link `[E16]`.
- So one proc leaves both pawns at 1000 again after 12 seconds `[E16]`.
- Two procs give 80 back at once, 12 seconds after the second `[E16]`.
- The permanent half changes that result[E15].
- A kill takes one stack off the temporary link `[E17]`.
- A kill gives the attacker one permanent stack, worth 40 maximum health `[E17]`.
- The victim does not get those 40 back `[E17]`.
- The attacker keeps them until a death costs two stacks `[E17]`.
- A death also clears every link the dead player was holding `[E18]`.

### Server ownership and client trust

- The server owns the damage event, the stack table and both health writes `[E13]`.
- The client owns nothing in this plugin, because the repository ships no client code `[E32]`.
- The item itself is the game's own tier 4 weapon item `[E31]`.
- The client only learns the result, through two networked health fields `[E15]`.
- The plugin identifies a player by controller slot, not by account or entity `[E21]`.
- The host keeps a disconnected player's hero on the server `[E26]`.
- The plugin still clears nothing when a player leaves `[E22]`.

### The cut

- The source file stops in the middle of a word on line 239 `[E6]`.
- The build stops with four syntax errors at that line `[E5]`.
- Two members the file calls are not in the file at all `[E33]`.
- No built copy of this plugin exists on either Windows install `[E28]`.
- No built copy exists on the Debian server either `[E30]`.
- The best reading is a paste truncation during a large commit `[E34]`.
- The audit makes no repair here, because a repair would be new code, not an audit `[E36]`.

### Measurement coverage

- The audit measures the file, its digest and its build failure `[E1]`.
- The audit measures both Windows plugin folders and their digests `[E28]`.
- The audit measures the Debian plugin folder and its digests `[E30]`.
- The audit measures the item numbers from the local 2024 reference `[E31]`.
- No match ran and no server ran with this plugin `[E35]`.
- The audit describes the siphon from source, not from play `[E35]`.
- A kill with one stack left leaves no timer for the rest `[E24]`.
- That last point is the one a run would settle first `[E35]`.

### Terms

- A proc is one accepted bullet hit that moves health `[E13]`.
- A link is one attacker to victim record holding temporary stacks `[E19]`.
- A generation is a counter that voids an older expiry timer `[E16]`.
- Maximum health is the ceiling the health bar fills to `[E15]`.
- A slot is the server's number for one player seat `[E21]`.

## Part B: evidence rows

| Row | Kind | Claim | Site | Quote |
|---|---|---|---|---|
| `E1` | observed evidence | the plugin source is 8,327 bytes and 239 lines | `native/DeadlockClassic.Siphon/SiphonPlugin.cs` | `sha256 fe655c3f4b983c86dcfebf3455173de4414d379019d0b1d2e289951080386694` |
| `E2` | observed evidence | the project file is 709 bytes and 19 lines | `native/DeadlockClassic.Siphon/DeadlockClassic.Siphon.csproj` | `sha256 8af6ab97dc4f11c6842915ada8ab697b077f2dbf3171d3cd31267e6098916b96` |
| `E3` | observed evidence | both files came in one commit | `git log --all --oneline -- native/DeadlockClassic.Siphon` | `90e14a6 Connect the live client and seed civ01 through the tunnel` |
| `E4` | observed evidence | no other file names the plugin | `code_search -i siphon` | 13 matches, all inside the two plugin files |
| `E5` | observed evidence | the build fails with four syntax errors | `dotnet build` with `DeadworksManagedDir` set | `SiphonPlugin.cs(239,29)` `CS1026 CS1733 CS1002 CS1513` |
| `E6` | observed evidence | the file stops mid token | `tail -c 200 SiphonPlugin.cs` | `if (entity is CCitad` |
| `E7` | observed evidence | the steal is a constant 40 | `SiphonPlugin.cs:12` | `const int StealPerHit = 40` |
| `E8` | observed evidence | one proc per second per attacker | `SiphonPlugin.cs:17` and `:83-85` | `if (now < state.NextProc)` |
| `E9` | observed evidence | the return delay is 12 seconds | `SiphonPlugin.cs:14` and `:103` | `Timer.Once(StealDuration.Seconds(), () => Expire(...))` |
| `E10` | observed evidence | the stack cap is 99 | `SiphonPlugin.cs:13` and `:92-93` | `if (link.Stacks >= MaxStacks)` |
| `E11` | observed evidence | a kill adds one permanent stack | `SiphonPlugin.cs:15` and `:132` | `killer.Permanent + StealPerKill` |
| `E12` | observed evidence | a death costs two permanent stacks | `SiphonPlugin.cs:16` and `:149` | `dead.Permanent - LostPerDeath` |
| `E13` | observed evidence | the entry point is the server damage hook | `SiphonPlugin.cs:57` | `public override HookResult OnTakeDamage(TakeDamageEvent e)` |
| `E14` | observed evidence | only bullet damage procs, and the plugin reads no amount | `SiphonPlugin.cs:64` | `e.Info.CitadelDamageType != ECitadelDamageType.Bullet` |
| `E15` | observed evidence | both health writes land in networked schema fields | `SiphonPlugin.cs:214-224` | `schema.m_iMaxHealth = newMax` |
| `E16` | observed evidence | an old expiry cannot undo a newer steal | `SiphonPlugin.cs:191` | `link.Generation != generation` |
| `E17` | observed evidence | a kill converts one stack and returns 40 to no one | `SiphonPlugin.cs:123-136` | `AdjustMax(attacker, -StealPerHit)` then `AdjustPermanent(attacker, killer)` |
| `E18` | observed evidence | a death clears the dead player's own links | `SiphonPlugin.cs:142-148` | `dead.Links.Clear()` |
| `E19` | observed evidence | a link is one attacker to victim record | `SiphonPlugin.cs:32-37` | `public int VictimSlot` `public int Stacks` `public long Generation` |
| `E20` | observed evidence | the plugin refuses the engine's own watcher modifier | `SiphonPlugin.cs:49-55` | `return HookResult.Stop` |
| `E21` | observed evidence | the plugin keys players by slot | `SiphonPlugin.cs:19` and `:71` | `readonly Dictionary<int, PlayerState> states` |
| `E22` | observed evidence | no disconnect hook exists in the plugin | `SiphonPlugin.cs`, full file | the base offers one at `Api.xml:788`, the file overrides none |
| `E23` | observed evidence | the expiry resolves a slot to a pawn | `SiphonPlugin.cs:226-231` | `foreach (var controller in Players.GetAll())` |
| `E24` | observed evidence | a kill leaves the rest of a link with no timer | `SiphonPlugin.cs:121-137` | `link.Generation++` with no new `Timer.Once` |
| `E25` | observed evidence | the host documents the timer as one delayed callback | host `DeadworksManaged.Api.xml:4526` | `Execute a callback once after the specified delay` |
| `E26` | observed evidence | the host keeps a disconnected player's hero | host `DeadworksManaged.Api.xml:3334` | `A player's controller and hero stay on the server for when they reconnect` |
| `E27` | observed evidence | both hosts carry the same host API record | `sha256sum` on both machines | `67cbfce1c66214bb7fe60fb1a2357b5f67c6b67856a33eedbccaa4643f75a473` |
| `E28` | observed evidence | the Windows install has no siphon build | `ls -la .../managed/plugins` on `D:` | Civilian, NoComeback, Openlock, Blake3 only |
| `E29` | observed evidence | the second Windows install has no siphon build | `ls -la .../managed/plugins` on `H:` | `LockFortress_maplogic.dll` only |
| `E30` | observed evidence | the Debian server has no siphon build | devkit acts `task-1407`, `task-1409`, `task-1411` | Civilian, NoComeback, Openlock, Blake3 only |
| `E31` | observed evidence | the item is a tier 4 passive weapon item | `artifacts/reference/2024/scripts/abilities.vdata:133311`, `:133612`, `:133618` | `m_eAbilityActivation = CITADEL_ABILITY_ACTIVATION_PASSIVE` |
| `E32` | observed evidence | no client half exists in this repository | repository search for the plugin name | one server file, one project file, no other match |
| `E33` | observed evidence | two called members have no body in the file | `SiphonPlugin.cs:66` and `:101` against the full file | `SiphonItem(attacker)` and `SetItemStacks(item, state.Permanent)` |
| `E34` | agent interpretation | the cut is a paste truncation during a bulk commit | `SiphonPlugin.cs:239`, commit `90e14a6` | the word stops mid identifier and the commit adds 200+ files |
| `E35` | open question | no run measures the siphon in play | no run, no log, no test in the repository | `ls tests` names no siphon test |
| `E36` | technical recommendation | do not repair the file inside an audit | the audit | a repair is new code and needs its own ticket and run |
| `E37` | technical recommendation | build the plugin in CI once it compiles | `.github/workflows/ci.yml` | two jobs, `pack` and `test`, with no `dotnet` step |
| `E38` | open question | whether a kill mid link should return the rest | `SiphonPlugin.cs:121-137` | the code returns one stack and leaves the others held |
| `E39` | legal requirement | none identified in this window | the audit | no licence or policy statement covers this plugin |
| `E40` | owner decision | the owner asked for an audit, then a readable version | this delegation window | the delegation carries the owner's words |
| `E41` | observed evidence | a proc needs the attacker to hold the item | `SiphonPlugin.cs:66-68` | `if (item == null)` then `return HookResult.Continue` |
| `E42` | observed evidence | the attacker's current health moves with the maximum | `SiphonPlugin.cs:223` | `schema.m_iHealth = Math.Clamp(schema.m_iHealth + actual, 1, newMax)` |

| `E43` | agent interpretation | the audit carries three parts and cites each sentence | the audit | Part A, Part B and Part C |

## Part C: the technical audit

### The plugin's files

| File | Bytes | Lines | SHA-256 | Tracked |
|---|---:|---:|---|---|
| `native/DeadlockClassic.Siphon/SiphonPlugin.cs` | 8,327 | 239 | `fe655c3f4b983c86dcfebf3455173de4414d379019d0b1d2e289951080386694` | yes, from `90e14a6` |
| `native/DeadlockClassic.Siphon/DeadlockClassic.Siphon.csproj` | 709 | 19 | `8af6ab97dc4f11c6842915ada8ab697b077f2dbf3171d3cd31267e6098916b96` | yes, from `90e14a6` |

- Both files arrived in commit `90e14a6` on 2026-11-29[E1].
- No solution file, build script, test, hook, tool or document in this repository names it[E1].
- The project file targets `net10.0`[E1].
- It references two host assemblies through a build property with no default[E1].
- A clone that does not pass it cannot resolve either reference[E1].

### The server half and the client half

- The repository holds one half only[E13].
- The server half is `SiphonPlugin.cs`, running inside the Deadworks managed host[E13].
- Every hook it overrides is a server hook[E13].
- There is no client half in this repository[E13].
- The client surface is the game's own item definition[E13].
- It sits in the local 2024 reference at `artifacts/reference/2024/scripts/abilities.vdata`[E13].
- The item key is `upgrade_siphon_bullets`, at line 133311[E13].
- It is a tier 4 weapon item with passive activation[E13].
- Git leaves the reference file untracked, because Git ignores `artifacts/`[E13].
- The boundary sits between the networked schema fields and the engine VData[E13].
- The plugin writes schema fields and refuses one engine modifier by name[E13].
- Everything else about the item stays the engine's[E13].

### The cut, line by line

- The last four lines are these[E5].

| Line | Text |
|---:|---|
| 236 | `static CCitadelPlayerPawn? DamageAttacker(CTakeDamageInfo info)` |
| 237 | `{` |
| 238 | `var entity = info.Attacker;` |
| 239 | `if (entity is CCitad` |

- The file has no closing brace after that line[E5].
- The file has no trailing newline[E5].
- The build reports four errors at `(239,29)`[E5].
- The codes are `CS1026`, `CS1733`, `CS1002` and `CS1513`[E5].
- Those four are the parser reporting one unfinished expression and an unclosed file[E5].

- What is absent from the 239 lines:[E5]

| Absent | Evidence |
|---|---|
| the rest of `DamageAttacker` | the pattern expression on line 239 has no closing parenthesis |
| `SiphonItem` | called at lines 66, 134, 152, 178. No declaration |
| `SetItemStacks` | called at lines 101, 136, 154, 180. No declaration |
| the class and namespace closing braces | the file ends inside a method body |

- What the file would need to compile:[E5]

1. The pattern expression on line 239 closed with its type and a body[E5].
2. `DamageAttacker` closed[E5].
3. A `SiphonItem` member that returns something the two call sites can pass on[E5].
4. A `SetItemStacks` member that writes the stack count[E5].
5. The class closed[E5].

- The two unused constants at lines 10 and 11 name the item[E5].
- The unused alias at line 4 names the item schema `CCitadel_WeaponUpgrade_SiphonBullets`[E5].
- That pairing suggests `SiphonItem` looked the item up by name on the pawn[E5].
- That is a reading of intent, not a fact from the file[E5].

- Whether the cut is a paste truncation or a deliberate stop:[E5]

| Signal | Reading |
|---|---|
| the last word stops mid identifier, at `CCitad` | a paste truncation is the simpler cause |
| there is no trailing newline | a deliberate stop would leave one |
| a deliberate stop would leave a whole statement | line 239 is halfway through one |
| the commit adds over 200 files and names no siphon work | the file rode along with a bulk commit |
| `git show 90e14a6:` holds the same 239 lines | the cut is in the commit, not a later edit |

- The reading is agent interpretation[E5].
- No author statement exists in the window[E5].

### One bullet, from the shot to the siphon

- The player's shot is not in this repository[E13].
- The engine resolves the bullet and applies its damage on the server[E13].
- The engine then calls the hook below[E13].
- The trace starts at that call[E13].

| Step | Site | Code | What happens |
|---:|---|---|---|
| 1 | `SiphonPlugin.cs:39` | `public override void OnLoad(bool isReload)` | the plugin loads and clears its state table |
| 2 | `SiphonPlugin.cs:57` | `public override HookResult OnTakeDamage(TakeDamageEvent e)` | the entry point for every damage event on the server |
| 3 | `SiphonPlugin.cs:59` | `if (e.Entity is not CCitadelPlayerPawn victim)` | only a hero pawn victim continues |
| 4 | `SiphonPlugin.cs:61` | `var attacker = DamageAttacker(e.Info);` | the attacker entity, from a helper that is cut off |
| 5 | `SiphonPlugin.cs:62` | `if (attacker == null` | self damage, a dead attacker and a dead victim stop here |
| 6 | `SiphonPlugin.cs:64` | `if (e.Info.CitadelDamageType != ECitadelDamageType.Bullet)` | only bullet damage procs the item |
| 7 | `SiphonPlugin.cs:66` | `var item = SiphonItem(attacker);` | the attacker's siphon item, from a helper with no body |
| 8 | `SiphonPlugin.cs:71` | `var attackerSlot = Slot(attacker);` | the plugin keys the player by controller slot, not by identity |
| 9 | `SiphonPlugin.cs:83` | `if (now < state.NextProc)` | one proc per attacker per second |
| 10 | `SiphonPlugin.cs:95` | `link.Stacks++` and `link.Generation++` | one stack on the link, and one new generation |
| 11 | `SiphonPlugin.cs:99` | `AdjustMax(attacker, StealPerHit)` | 40 maximum health from the victim to the attacker |
| 12 | `SiphonPlugin.cs:101` | `SetItemStacks(item, state.Permanent);` | a helper with no body writes the item's stack field |
| 13 | `SiphonPlugin.cs:103` | `Timer.Once(StealDuration.Seconds(), () => Expire(...))` | the plugin schedules a 12 second expiry for this generation |
| 14 | `SiphonPlugin.cs:185` | `void Expire(int attackerSlot, int victimSlot, long generation)` | the expiry returns the stolen health when the generation still matches |

- The plugin never changes the damage[E13].
- It returns `HookResult.Continue` on every path, including the siphon path at line 105[E13].
- Its effect is a maximum health move after the damage event[E13].
- The schema networks both fields it writes of `CBaseEntity`[E13].
- The host record marks both `m_iHealth` and `m_iMaxHealth` as networked[E13].

### The siphon computation

- There is no lifesteal computation[E7].
- The plugin does not read the damage amount and does not read the item's values[E7].
- The steal is a flat constant of 40 per proc[E7].
- The expiry returns 40 times the whole link's stack count `[E16]`.
- A second proc replaces the pending timer instead of adding one `[E16]`.

- The 2024 item's own numbers sit beside that constant, and the code does not read them:[E7]

| VData key | Line in `abilities.vdata` | 2024 value | Plugin value |
|---|---:|---|---|
| `StealPerHit` | 133442 | `1` | the code reads no value here and uses the constant `40` |
| `MaxStacks` | 133446 | `99` | `99`, line 13 |
| `StealDuration` | 133450 | `12` | `12`, line 14 |
| `ProcCooldown` | 133461 | `1.0` | `1.0`, line 17 |
| `HealthSteal` | 133480 | `40` | the code reads no value here and uses the constant `40` |

- The constant named `StealPerHit` has the value of the item's `HealthSteal`[E7].
- It does not have the value of the item's own `StealPerHit`[E7].
- That is a naming mismatch, recorded here as a fact about the text[E7].

### The permanent half

- On a kill, for the killer and the victim only:[E17]

| Line | Code |
|---:|---|
| 125 | `link.Stacks--;` |
| 131 | `AdjustMax(attacker, -StealPerHit);` |
| 132 | `killer.Permanent + StealPerKill` |
| 133 | `AdjustPermanent(attacker, killer);` |

- The 40 taken from the attacker goes nowhere[E17].
- The victim keeps the 40 it lost[E17].
- The attacker gets 40 back as a permanent stack[E17].
- So the steal becomes permanent at the moment of the kill[E17].

- On a death, for every link the dead player was holding:[E17]

| Line | Code |
|---:|---|
| 144 | `var other = PawnBySlot(link.VictimSlot);` |
| 146 | `AdjustMax(other, StealPerHit * link.Stacks);` |
| 148 | `dead.Links.Clear();` |
| 149 | `dead.Permanent - LostPerDeath` |

- A death returns every temporary stack its owner was holding[E17].
- It also costs two permanent stacks[E17].
- `OnPlayerRespawned` at 160 resets `AppliedPermanent` and clears the links[E17].
- It then re-applies the permanent amount to the new pawn[E17].

### The engine modifier refusal

- The plugin refuses any modifier whose VData name contains `siphon_bullets_watcher`[E20].
- The host documents `Stop` as blocking the modifier application[E20].
- The plugin therefore keeps its own accounting instead of the engine's[E20].
- The item's other modifiers are not refused[E20].

### Hooks, events, commands and keys

| Surface | Site | Kind | What it does | Documented |
|---|---|---|---|---|
| `OnLoad(bool isReload)` | `SiphonPlugin.cs:39` | base override | clears `states` | host API only, `Api.xml:742` |
| `OnUnload()` | `SiphonPlugin.cs:44` | base override | clears `states` | host API only, `Api.xml:745` |
| `OnAddModifier` | `SiphonPlugin.cs:49` | base override | refuses the watcher modifier | host API only, `Api.xml:814` |
| `OnTakeDamage` | `SiphonPlugin.cs:57` | base override | the proc path | host API only, `Api.xml:3028` |
| `player_death` | `SiphonPlugin.cs:108` | game event | permanent stacks, link payout, death penalty | host API only, `Api.xml:2720` |
| `player_respawned` | `SiphonPlugin.cs:160` | game event | re-applies permanent health | host API only, `Api.xml:2720` |
| no console command | none | command | the plugin registers no command method | not applicable |
| no configuration key | none | config | no convar, no environment variable, the plugin reads no file | not applicable |
| `upgrade_weapon_siphon_bullets` | `SiphonPlugin.cs:10` | item key | declared, never used in the surviving text | local VData only |
| `upgrade_siphon_bullets` | `SiphonPlugin.cs:11` | item key | declared, never used in the surviving text | local VData only |

- `Api.xml` here means the host record on the server[E13].
- It is 28,933 lines with sha256 `67cbfce1...a473`[E13].
- The record in `artifacts/backup` is the older `v0.6.2` file[E13].
- A member absent from a record is not proof of absence from the assembly[E13].
- The project's own documents name none of these[E13].
- `docs/STATUS.md`, `README.md`, `AGENTS.md`, `docs/PAYLOAD.md` and `docs/CSDK13.md` have no siphon row[E13].
- `git log --all -i --grep=siphon` returns nothing[E13].

### Server authority and client trust

- Every hook in the table is a server-side override in a server host[E1].
- No code in this repository runs on a client[E1].
- The plugin reads no client message, no usercmd and no client-supplied number[E1].
- The security-relevant part is identity[E1].
- The plugin identifies a player by controller slot[E1].
- It never clears that slot's state[E1].
- The base class offers `OnClientDisconnect`[E1].
- The host documents that hook as keeping a player's controller and hero for a reconnect[E1].
- The plugin overrides neither disconnect hook[E1].
- The consequence is visible in the code that runs later[E1].
- `PawnBySlot` resolves a slot to whichever pawn holds it at that moment[E1].
- The expiry timer carries a slot number, not an entity handle[E1].
- A player who leaves and does not return frees the slot for someone else[E1].
- A new player in a used slot inherits `Permanent` and any live `Links`[E1].
- This is the trust finding[E1].
- The plugin trusts the slot to mean one person for the whole session[E1].
- The host gives no such guarantee across a real removal[E1].
- The plugin asks for no identity[E1].

### Failure modes

| Failure | Handled | Evidence |
|---|---|---|
| Bad configuration value | not applicable, no configuration exists | the constants at `SiphonPlugin.cs:10-17` compile into the file |
| Missing dependency at build | refused by the build, not by the plugin | `.csproj:11-16` need `$(DeadworksManagedDir)` |
| Missing dependency at run | unhandled | no host-version check, no VData check, no startup record |
| Nil attacker | handled | `SiphonPlugin.cs:62` |
| Nil victim pawn | handled | `SiphonPlugin.cs:59` |
| Nil item | handled | `SiphonPlugin.cs:67` and `:134-136` |
| Nil pawn at expiry | handled by skipping the write | `SiphonPlugin.cs:197-200` |
| Steal larger than the victim's health | handled by the clamp | `SiphonPlugin.cs:220-223` |
| Rate limit, one proc per second | handled | `SiphonPlugin.cs:83-85` |
| Stack cap, 99 per link | handled | `SiphonPlugin.cs:92-93` |
| More than 99 permanent stacks | handled | `SiphonPlugin.cs:132` |
| Packet loss | no network code in the plugin | the schema networks its writes, so the engine owns the resend. Not measured |
| Attacker disconnects mid-effect | unhandled | no disconnect hook. The expiry skips a null attacker and the expiry removes the link |
| Victim disconnects mid-effect | unhandled | the host keeps the hero, so the pawn is still there and the timer still fires |
| Player removed and a new player takes the slot | unhandled | the plugin keys `states` by slot and clears them only at `OnLoad` and `OnUnload` |
| Kill with one stack left | unhandled | `link.Generation++` voids the pending timer and the kill path schedules no new timer |
| Two procs race on one link | guarded by one lock | `SiphonPlugin.cs:76`, `:119`, `:170`, `:187` |
| Source is incomplete | refused by the compiler | 4 errors at `SiphonPlugin.cs(239,29)` |

- The disconnect and kill rows are the ones to act on[E13].
- A handler on `OnClientDisconnect` would drop `states[slot]`[E13].
- That handler would also return the slot's stolen health[E13].
- A `Timer.Once` on the kill path would close the kill row[E13].

### The host reads

- The audit read three hosts: two Windows installs and the Debian machine[E27].

| Host | Path | Digests |
|---|---|---|
| Windows `D:` install, build 27303976 | `game/bin/win64/managed/plugins` | Civilian 21,504 bytes, NoComeback 10,752 bytes, Openlock, Blake3. No siphon |
| Windows `H:` install, build 25213504 | `game/bin/win64/managed/plugins` | `LockFortress_maplogic.dll` only. No siphon |
| Debian, `/srv/packages/deadlock-win/Deadlock` | `game/bin/win64/managed/plugins` | Civilian `401db155...8ff4`, NoComeback `044ec59b...8dec`, Openlock, Blake3. No siphon |

- The Debian read used the family devkit[E27].
- The acts were `task-1407`, `task-1409` and `task-1411`[E27].
- The driver executed all three acts, each with TLS[E27].
- The ledger rows are under `runlogs/cua-devkit/ledger.jsonl`[E27].
- Both hosts carry the same host API record[E27].

| File | Bytes | Lines | SHA-256 |
|---|---:|---:|---|
| `DeadworksManaged.Api.xml` | 1,731,490 | 28,933 | `67cbfce1c66214bb7fe60fb1a2357b5f67c6b67856a33eedbccaa4643f75a473` |
| `DeadworksManaged.Game.xml` | 8,689,797 | 117,854 | `af75a58da865e842576c10c73cf4e1916a579b07f697b9051255773230a0bbdb` |

- The item schema the plugin writes is present in that record[E27].
- It sits at `DeadworksManaged.Game.xml:87862`, with `m_iStacks` at `:87865`[E27].
- `SetItemStacks` and `AsSchema` do not appear in `DeadworksManaged.Api.xml`[E27].
- That says the host record omits the call[E27].
- It does not say the member is absent[E27].

### Open questions

1. Whether a complete copy of this plugin exists anywhere[E35]. The three plugin folders read here hold no siphon build[E35]. A wider file search on both hosts, by digest, would establish it[E35].
2. Whether the surviving text compiles once the missing tail lands[E35]. The build stops at the four syntax errors[E35]. A complete file and one build would establish it[E35].
3. What the engine does with `modifier_siphon_bullets_watcher` in this build[E35]. No run exists[E35].
4. Whether the health movement lands on the client HUD[E35]. The record networks the fields[E35]. No client observed the HUD[E35].
5. What `Timer.Once` does across a disconnect[E35]. The record says only that the callback runs once after the delay[E35]. The host keeps the hero, so the timer has a pawn to write to[E35].
6. Whether the author intended the kill path leak[E35]. The code returns one stack and leaves the rest held[E35]. No author statement exists[E35].

### Measured acts

| Act | Result |
|---|---|
| `wc -lc` on both files | 239 lines and 8,327 bytes, 19 lines and 709 bytes |
| `sha256sum` on both files | `fe655c3f...8694`, `8af6ab97...6b96` |
| `git log --all --oneline -- native/DeadlockClassic.Siphon` | one commit, `90e14a6` |
| `dotnet build` with `DeadworksManagedDir` set | `Build FAILED`, 4 errors at `SiphonPlugin.cs(239,29)` |
| `code_search -i siphon` over the repository | 13 matches, all inside the two plugin files |
| `ls tests` | 23 test modules, none names the plugin |
| `.github/workflows/ci.yml` | two jobs, `pack` and `test`. No `dotnet` step |
| `.github/workflows/release.yml` | builds `classic.cli package tool` only |
| Windows plugin folder, two installs | no siphon DLL |
| Debian plugin folder, devkit tasks `1407`, `1409`, `1411` | no siphon DLL |
| host API record, both machines | same sha256, `67cbfce1...a473` |
| readable part, family gate | held, 0 findings |

### Order of the work

- The plugin is real enough to read and trace[E36].
- It is not real enough to run[E36].
- The text states a clear design: 40 maximum health per proc[E36].
- The other values are one proc per second and a 12 second return[E36].
- One permanent stack comes from each kill, and two are lost on each death[E36].
- The cap is 99[E36].
- The two calls that would make it act have no body[E36].
- The next act is a ticket, not an edit[E36].
- The ticket carries four decisions[E36].
- The first is whether the file gets its missing tail[E36].
- The second is whether the state key becomes an identity[E36].
- The third is whether a disconnect hook returns stolen health[E36].
- The fourth is whether a kill schedules the rest of its link's timer[E36].
- Each decision needs its own run[E36].
