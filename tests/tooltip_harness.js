"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const SCRIPT_PATH = process.env.CLASSIC_TOOLTIP_SCRIPT || path.join(__dirname, "..", "payload", "panorama", "scripts", "classic_tooltip.js");
const SCENARIO = process.argv[2] || "";

if (!fs.existsSync(SCRIPT_PATH)) {
    console.error("missing " + SCRIPT_PATH);
    process.exit(2);
}

const SCRIPT = fs.readFileSync(SCRIPT_PATH, "utf8");

const DIFF = {
    abilities: {
        "bullet dance": {
            name: "Bullet Dance",
            properties: {
                AbilityCooldown: { classic: "160", modern: "165" },
                AbilityDuration: { classic: "3.0", modern: "3.5" },
                BonusFireRate: { classic: "20", modern: "25" },
                EvasionPercent: { classic: "50", modern: "30" }
            },
            labels: {
                AbilityCooldown: "Cooldown",
                AbilityDuration: "Duration",
                BonusFireRate: "Bonus Fire Rate",
                EvasionPercent: "Evasion"
            },
            upgrades: [
                { tier: 0, classic_text: "5 Damage", modern_text: "7 Damage" },
                { tier: 1, classic_text: "1 Target", modern_text: "2 Targets" }
            ]
        },
        "context ability": {
            name: "Context Ability",
            properties: {
                ImbuedBonusDuration: { classic: "30", modern: null, removed: true }
            },
            labels: {
                ImbuedBonusDuration: "Imbued Ability Duration"
            },
            upgrades: []
        },
        "hidden label ability": {
            name: "Hidden Label Ability",
            properties: {
                BulletLifestealPercent: { classic: "30", modern: "35" }
            },
            labels: {
                BulletLifestealPercent: "Bullet Lifesteal"
            },
            upgrades: []
        },
        "duplicate value ability": {
            name: "Duplicate Value Ability",
            properties: {
                AbilityLifestealPercentHero: { classic: "35", modern: "30" }
            },
            labels: {
                AbilityLifestealPercentHero: "Spirit Lifesteal"
            },
            upgrades: []
        },
        "important stat ability": {
            name: "Important Stat Ability",
            properties: {
                AbilityLifestealPercentHero: { classic: "35", modern: "30" }
            },
            labels: {
                AbilityLifestealPercentHero: "Spirit Lifesteal"
            },
            upgrades: []
        }
    },
    items: {}
};

function createDom() {
    const stats = { created: 0, hides: 0, unhides: 0, textSets: 0, deletes: 0 };

    class Panel {
        constructor(type, id) {
            this.type = type;
            this.id = id || "";
            this.children = [];
            this.parent = null;
            this.classes = new Set();
            this.deleted = false;
            this._visible = true;
            if (type === "Label") {
                this._text = "";
                Object.defineProperty(this, "text", {
                    get: () => this._text,
                    set: (value) => {
                        this._text = String(value);
                        stats.textSets += 1;
                    },
                    configurable: true
                });
            }
            Object.defineProperty(this, "visible", {
                get: () => this._visible,
                set: (value) => {
                    this._visible = !!value;
                    if (this._visible) stats.unhides += 1;
                    else stats.hides += 1;
                },
                configurable: true
            });
        }
        AddClass(name) {
            this.classes.add(name);
        }
        RemoveClass(name) {
            this.classes.delete(name);
        }
        BHasClass(name) {
            return this.classes.has(name);
        }
        GetChildCount() {
            return this.children.length;
        }
        GetChild(index) {
            return this.children[index] || null;
        }
        Children() {
            return this.children.slice();
        }
        GetParent() {
            return this.parent;
        }
        GetType() {
            return this.type;
        }
        GetID() {
            return this.id;
        }
        FindChildTraverse(id) {
            for (const child of this.children) {
                if (child.id === id) return child;
                const found = child.FindChildTraverse(id);
                if (found) return found;
            }
            return null;
        }
        DeleteAsync() {
            stats.deletes += 1;
            this.deleted = true;
            if (this.parent) {
                const index = this.parent.children.indexOf(this);
                if (index >= 0) this.parent.children.splice(index, 1);
            }
        }
    }

    const dom = { stats };
    dom.Panel = Panel;
    dom.create = (type, parent, id) => {
        const panel = new Panel(type, id);
        if (parent) {
            panel.parent = parent;
            parent.children.push(panel);
        }
        stats.created += 1;
        return panel;
    };
    return dom;
}

function makeAbilityDom() {
    const dom = createDom();
    const root = dom.create("Panel", null, "root");
    root.AddClass("AbilityDetailsPanel");

    const name = dom.create("Label", root, "");
    name.AddClass("AbilityName");
    name.text = "Bullet Dance";

    function header(id, value) {
        const panel = dom.create("Panel", root, id);
        const label = dom.create("Label", panel, "");
        label.AddClass("CitadelModifiedAttributeLabel");
        label.text = value;
        return label;
    }

    const cooldown = header("AbilityCooldown", "160");
    header("AbilityDuration", "0");

    const prop = dom.create("Panel", root, "");
    prop.AddClass("CitadelModifiedAttributeLabel");
    const propName = dom.create("Label", prop, "");
    propName.AddClass("AbilityPropertyName");
    propName.text = "Bonus Fire Rate";
    const current = dom.create("Panel", prop, "CurrentValue");
    const values = dom.create("Label", current, "");
    values.AddClass("LabelsText");
    values.text = "20";
    const contents = dom.create("Panel", prop, "");
    contents.AddClass("AttributeContents");

    const box = dom.create("Panel", root, "");
    box.AddClass("ImportantStatBox");
    const statType = dom.create("Label", box, "");
    statType.AddClass("ImportantStatType");
    statType.text = "Evasion";
    const statValue = dom.create("Label", box, "ImportantStatValue");
    statValue.AddClass("CitadelModifiedAttributeLabel");
    statValue.text = "50%";

    const upgrades = dom.create("Panel", root, "upgradesPanel");
    upgrades.AddClass("abilityUpgradesPanel");
    const innerName = dom.create("Label", upgrades, "AbilityName");
    innerName.text = "Bullet Dance";

    function card(text) {
        const panel = dom.create("Panel", upgrades, "");
        panel.AddClass("abilityUpgrade");
        const desc = dom.create("Label", panel, "upgradeDesc");
        desc.text = text;
        return desc;
    }

    const descs = [card("7 Damage"), card("2 Targets")];
    return { dom, root, upgrades, cooldown, prop, current, statValue, descs };
}

function walk(panel, visit) {
    visit(panel);
    for (const child of panel.children) walk(child, visit);
}

function rows(root) {
    const result = [];
    walk(root, (panel) => {
        if (panel !== root && panel.BHasClass("ClassicInline")) {
            if (!result.includes(panel)) result.push(panel);
            return;
        }
        if (panel.BHasClass("ClassicInlineValue") || panel.BHasClass("ClassicLabelCompare")) {
            const row = panel.parent;
            if (row && !result.includes(row)) result.push(row);
        }
    });
    return result;
}

function rowText(row) {
    const parts = [];
    walk(row, (panel) => {
        if (typeof panel.text === "string") parts.push(panel.text);
    });
    return parts.join("");
}

function rowValues(row) {
    const parts = [];
    walk(row, (panel) => {
        if (typeof panel.text !== "string") return;
        if (panel.BHasClass("ClassicName")) return;
        if (panel.BHasClass("ClassicHidden") || panel.visible === false) return;
        if (panel.BHasClass("ClassicLabelCompare")) {
            const tail = panel.text.match(/([+\-\d][^\s]*\u2192[^\s]+)$/);
            if (tail) parts.push(tail[1].replace(/\u0336/g, "").replace(/\s*\u2192\s*/g, "\u2192"));
            return;
        }
        if (!/[0-9]|\u2192/.test(panel.text)) return;
        parts.push(panel.text.replace(/\u0336/g, "").replace(/\s*\u2192\s*/g, "\u2192"));
    });
    return parts.join("");
}

function makeHiddenLabelDom() {
    const dom = createDom();
    const root = dom.create("Panel", null, "root");
    root.AddClass("AbilityDetailsPanel");
    const ability = dom.create("Label", root, "");
    ability.AddClass("AbilityName");
    ability.text = "Hidden Label Ability";
    const row = dom.create("Panel", root, "");
    row.AddClass("CitadelModifiedAttributeLabel");
    const name = dom.create("Label", row, "");
    name.AddClass("AdditionalText");
    name.text = "Bullet Lifesteal";
    const value = dom.create("Label", row, "");
    value.AddClass("LabelsText");
    value.text = "30";
    return { dom, root };
}

function makeDuplicateValueDom() {
    const dom = createDom();
    const root = dom.create("Panel", null, "root");
    root.AddClass("AbilityDetailsPanel");
    const ability = dom.create("Label", root, "");
    ability.AddClass("AbilityName");
    ability.text = "Duplicate Value Ability";
    for (const labelText of ["Spirit Lifesteal", "Bullet Lifesteal"]) {
        const row = dom.create("Panel", root, "");
        row.AddClass("CitadelModifiedAttributeLabel");
        const name = dom.create("Label", row, "");
        name.AddClass("AdditionalText");
        name.text = labelText;
        const value = dom.create("Label", row, "");
        value.AddClass("LabelsText");
        value.text = "30";
    }
    return { dom, root };
}

function addImportantStatBox(dom, root, type, name) {
    const box = dom.create("Panel", root, "");
    box.AddClass("ImportantStatBox");
    const content = dom.create("Panel", box, "");
    content.AddClass("ImportantStatContent");
    const imageValue = dom.create("Panel", content, "");
    imageValue.AddClass("ImportantStatImageValueContainer");
    const value = dom.create("Label", imageValue, "ImportantStatValue");
    value.AddClass("CitadelModifiedAttributeLabel");
    value.text = "30";
    const labels = dom.create("Panel", content, "");
    labels.AddClass("ImportantStatLabelsContainer");
    const typeLabel = dom.create("Label", labels, "");
    typeLabel.AddClass("ImportantStatType");
    typeLabel.text = type;
    const nameLabel = dom.create("Label", labels, "");
    nameLabel.AddClass("ImportantStatLabel");
    nameLabel.text = name;
}

function makeImportantStatDom() {
    const dom = createDom();
    const root = dom.create("Panel", null, "root");
    root.AddClass("AbilityDetailsPanel");
    const ability = dom.create("Label", root, "");
    ability.AddClass("AbilityName");
    ability.text = "Important Stat Ability";
    addImportantStatBox(dom, root, "Spirit", "Lifesteal");
    addImportantStatBox(dom, root, "Bullet", "Lifesteal");
    return { dom, root };
}

function makePlainStatDom() {
    const dom = createDom();
    const root = dom.create("Panel", null, "root");
    root.AddClass("AbilityDetailsPanel");
    const ability = dom.create("Label", root, "");
    ability.AddClass("AbilityName");
    ability.text = "Duplicate Value Ability";
    for (const labelText of ["Spirit Lifesteal", "Bullet Lifesteal"]) {
        const row = dom.create("Panel", root, "");
        row.AddClass("CitadelModifiedAttributeLabel");
        const value = dom.create("Label", row, "");
        value.AddClass("LabelsText");
        value.text = "+30%";
        const name = dom.create("Label", row, "");
        name.text = labelText;
    }
    return { dom, root };
}

function makeBareDom() {
    const dom = createDom();
    const root = dom.create("Panel", null, "root");
    root.AddClass("AbilityDetailsPanel");
    const name = dom.create("Label", root, "");
    name.AddClass("AbilityName");
    name.text = "Context Ability";
    const bare = dom.create("Label", root, "");
    bare.AddClass("CitadelModifiedAttributeLabel");
    bare.text = "30";
    return { dom, root };
}

function hiddenCount(root) {
    let count = 0;
    walk(root, (panel) => {
        if (panel.BHasClass("ClassicHidden")) count += 1;
    });
    return count;
}

function snapshot(dom) {
    return Object.assign({}, dom.stats);
}

function assert(condition, message) {
    if (!condition) throw new Error(message);
}

function unchanged(before, after, label) {
    for (const key of Object.keys(before)) {
        assert(before[key] === after[key], label + ": " + key + " " + before[key] + " -> " + after[key]);
    }
}

function makeContext(dom, root) {
    const scheduled = [];
    const context = {
        $: {
            GetContextPanel: () => root,
            CreatePanel: (type, parent, id) => dom.create(type, parent, id),
            Schedule: (delay, callback) => {
                scheduled.push(callback);
                return scheduled.length;
            }
        },
        ClassicDiff: DIFF
    };
    vm.createContext(context);
    vm.runInContext(SCRIPT, context, { filename: SCRIPT_PATH });
    return { root, scheduled };
}

function runTick(instance) {
    const callback = instance.scheduled.shift();
    assert(callback, "no scheduled tick");
    callback();
}

function runTicks(instance, count) {
    for (let i = 0; i < count; i += 1) runTick(instance);
}

function arrowCount(value) {
    return (String(value).match(/\u2192/g) || []).length;
}

function scenarioRepeatedTicks() {
    const fixture = makeAbilityDom();
    const instance = makeContext(fixture.dom, fixture.root);
    runTick(instance);
    assert(rows(fixture.root).length === 4, "initial rows " + rows(fixture.root).length);
    assert(hiddenCount(fixture.root) === 4, "initial hidden " + hiddenCount(fixture.root));
    for (const desc of fixture.descs) assert(arrowCount(desc.text) === 1, "initial arrow " + desc.text);
    const built = snapshot(fixture.dom);
    runTicks(instance, 10);
    unchanged(built, snapshot(fixture.dom), "repeated ticks");
    assert(rows(fixture.root).length === 4, "rows after ticks " + rows(fixture.root).length);
    assert(hiddenCount(fixture.root) === 4, "hidden after ticks " + hiddenCount(fixture.root));
    for (const desc of fixture.descs) assert(arrowCount(desc.text) === 1, "arrow after ticks " + desc.text);
}

function scenarioParentChild() {
    const fixture = makeAbilityDom();
    const instance = makeContext(fixture.dom, fixture.root);
    runTick(instance);
    const texts = rows(fixture.root).map(rowValues);
    assert(rows(fixture.root).length === 4, "rows " + rows(fixture.root).length + " " + JSON.stringify(texts));
    assert(texts.filter((value) => value === "30\u219250").length === 0, "parent value duplicated");
    assert(texts.filter((value) => value === "30%\u219250%").length === 1, "stat row missing");
    assert(texts.filter((value) => value === "165\u2192160").length === 1, "cooldown row missing");
    assert(hiddenCount(fixture.root) === 4, "hidden " + hiddenCount(fixture.root));
    const labels = rows(fixture.root).map(rowText);
    assert(labels.filter((value) => value.indexOf("Cooldown") !== -1).length === 1, "cooldown context missing");
    assert(labels.filter((value) => value.indexOf("Bonus Fire Rate") !== -1).length === 0, "duplicate property context");
}

function scenarioNestedOuterFirst() {
    const fixture = makeAbilityDom();
    const outer = makeContext(fixture.dom, fixture.root);
    runTick(outer);
    const built = snapshot(fixture.dom);
    const inner = makeContext(fixture.dom, fixture.upgrades);
    assert(inner.scheduled.length === 0, "inner ticker started under active outer");
    unchanged(built, snapshot(fixture.dom), "nested start");
    runTicks(outer, 5);
    unchanged(built, snapshot(fixture.dom), "nested repeated ticks");
    assert(rows(fixture.root).length === 4, "nested rows " + rows(fixture.root).length);
    for (const desc of fixture.descs) assert(arrowCount(desc.text) === 1, "nested arrow " + desc.text);
}

function scenarioNestedInnerFirst() {
    const fixture = makeAbilityDom();
    const inner = makeContext(fixture.dom, fixture.upgrades);
    const outer = makeContext(fixture.dom, fixture.root);
    runTick(inner);
    runTick(outer);
    assert(inner.scheduled.length === 0, "inner kept ticking");
    assert(rows(fixture.root).length === 4, "inner-first rows " + rows(fixture.root).length);
    for (const desc of fixture.descs) {
        assert(arrowCount(desc.text) === 1, "inner-first arrow " + desc.text);
        assert(desc.text.indexOf("5 Damage") !== -1 || desc.text.indexOf("1 Target") !== -1, "inner-first classic missing " + desc.text);
    }
    const built = snapshot(fixture.dom);
    runTicks(outer, 5);
    unchanged(built, snapshot(fixture.dom), "inner-first repeated ticks");
}

function scenarioContentChange() {
    const fixture = makeAbilityDom();
    const instance = makeContext(fixture.dom, fixture.root);
    runTick(instance);
    const built = snapshot(fixture.dom);
    fixture.cooldown.text = "165";
    const mutated = snapshot(fixture.dom);
    runTick(instance);
    unchanged(mutated, snapshot(fixture.dom), "first changed tick");
    runTick(instance);
    const rebuilt = snapshot(fixture.dom);
    assert(rebuilt.deletes === built.deletes + 3, "rebuild deletes " + (rebuilt.deletes - built.deletes));
    assert(rows(fixture.root).length === 4, "changed rows " + rows(fixture.root).length);
    assert(hiddenCount(fixture.root) === 4, "changed hidden " + hiddenCount(fixture.root));
    for (const desc of fixture.descs) assert(arrowCount(desc.text) === 1, "changed arrow " + desc.text);
    runTick(instance);
    unchanged(rebuilt, snapshot(fixture.dom), "settled changed tick");
}

function scenarioContext() {
    const fixture = makeBareDom();
    const instance = makeContext(fixture.dom, fixture.root);
    runTick(instance);
    const built = rows(fixture.root);
    assert(built.length === 1, "context rows " + built.length);
    assert(rowValues(built[0]) === "\u2014\u219230", "context values " + rowValues(built[0]));
    assert(rowText(built[0]).indexOf("Imbued Ability Duration") !== -1, "context label missing " + rowText(built[0]));
    const snapshotAfter = snapshot(fixture.dom);
    runTicks(instance, 5);
    unchanged(snapshotAfter, snapshot(fixture.dom), "context repeated ticks");
}

function scenarioHiddenLabel() {
    const fixture = makeHiddenLabelDom();
    const instance = makeContext(fixture.dom, fixture.root);
    runTick(instance);
    const built = rows(fixture.root);
    assert(built.length === 1, "hidden-label rows " + built.length);
    assert(rowValues(built[0]) === "35\u219230", "hidden-label values " + rowValues(built[0]));
    assert(rowText(built[0]).indexOf("Bullet Lifesteal") !== -1, "hidden-label context missing " + rowText(built[0]));
    const snapshotAfter = snapshot(fixture.dom);
    runTicks(instance, 5);
    unchanged(snapshotAfter, snapshot(fixture.dom), "hidden-label repeated ticks");
}

function scenarioDuplicateValue() {
    const fixture = makeDuplicateValueDom();
    const instance = makeContext(fixture.dom, fixture.root);
    runTick(instance);
    const built = rows(fixture.root);
    assert(built.length === 1, "duplicate-value rows " + built.length);
    const texts = built.map(rowText).join(" | ");
    assert(texts.indexOf("Spirit Lifesteal") !== -1, "duplicate-value spirit missing " + texts);
    assert(rowValues(built[0]) === "30\u219235", "duplicate-value values " + texts);
    const page = rowText(fixture.root);
    assert(page.indexOf("Bullet Lifesteal") !== -1, "duplicate-value bullet native label missing " + page);
    assert(page.indexOf("Bullet Lifesteal30\u219235") === -1, "duplicate-value bullet falsely diffed " + page);
    const snapshotAfter = snapshot(fixture.dom);
    runTicks(instance, 5);
    unchanged(snapshotAfter, snapshot(fixture.dom), "duplicate-value repeated ticks");
}

function scenarioPlainStat() {
    const fixture = makePlainStatDom();
    const instance = makeContext(fixture.dom, fixture.root);
    runTick(instance);
    const built = rows(fixture.root);
    assert(built.length === 1, "plain-stat rows " + built.length);
    assert(rowValues(built[0]).indexOf("35") !== -1, "plain-stat spirit values " + rowValues(built[0]));
    const page = rowText(fixture.root);
    assert(page.indexOf("Bullet Lifesteal") !== -1, "plain-stat bullet label missing " + page);
    assert(page.indexOf("Bullet Lifesteal+35") === -1, "plain-stat bullet falsely diffed " + page);
    const snapshotAfter = snapshot(fixture.dom);
    runTicks(instance, 5);
    unchanged(snapshotAfter, snapshot(fixture.dom), "plain-stat repeated ticks");
}

function scenarioImportantStat() {
    const fixture = makeImportantStatDom();
    const instance = makeContext(fixture.dom, fixture.root);
    runTick(instance);
    const built = rows(fixture.root);
    assert(built.length === 1, "important-stat rows " + built.length);
    assert(rowValues(built[0]) === "30\u219235", "important-stat values " + rowValues(built[0]));
    const page = rowText(fixture.root);
    assert(page.indexOf("Spirit Lifesteal") !== -1, "important-stat spirit label missing " + page);
    assert(page.indexOf("BulletLifesteal") !== -1, "important-stat bullet label missing " + page);
    assert(page.indexOf("Bullet Lifesteal30\u219235") === -1, "important-stat bullet falsely diffed " + page);
    const snapshotAfter = snapshot(fixture.dom);
    runTicks(instance, 5);
    unchanged(snapshotAfter, snapshot(fixture.dom), "important-stat repeated ticks");
}

const scenarios = {
    "repeated-ticks": scenarioRepeatedTicks,
    "parent-child": scenarioParentChild,
    "nested-outer-first": scenarioNestedOuterFirst,
    "nested-inner-first": scenarioNestedInnerFirst,
    "content-change": scenarioContentChange,
    "context": scenarioContext,
    "hidden-label": scenarioHiddenLabel,
    "duplicate-value": scenarioDuplicateValue,
    "plain-stat": scenarioPlainStat,
    "important-stat": scenarioImportantStat
};

try {
    const scenario = scenarios[SCENARIO];
    assert(scenario, "unknown scenario " + SCENARIO);
    scenario();
    console.log("ok " + SCENARIO);
} catch (error) {
    console.error("fail " + SCENARIO + ": " + error.message);
    process.exitCode = 1;
}
