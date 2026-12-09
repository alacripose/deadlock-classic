(function () {
    "use strict";

    var abilityIndex = null;
    var itemIndex = null;
    var inlineSerial = 0;
    var state = {
        rows: [],
        hidden: [],
        texts: [],
        modified: [],
        signature: null,
        pending: null
    };
    var headerIds = [
        "AbilityCooldown",
        "AbilityDuration",
        "AbilityCastRange",
        "AbilityChannelTime",
        "AbilityCooldownBetweenCharge",
        "AbilityCharges",
        "Radius"
    ];

    function normalize(value) {
        return String(value || "").toLowerCase().replace(/<[^>]*>/g, " ").replace(/[^a-z0-9]+/g, " ").replace(/^\s+|\s+$/g, "");
    }

    function data() {
        try { return typeof ClassicDiff !== "undefined" ? ClassicDiff : null; } catch (e) { return null; }
    }

    function indexSet(collection) {
        var result = {};
        if (!collection) return result;
        for (var key in collection) {
            if (!collection.hasOwnProperty(key)) continue;
            var entity = collection[key];
            var name = normalize(entity.name);
            if (name && !result[name]) result[name] = entity;
            result[normalize(key)] = entity;
        }
        return result;
    }

    function abilitySet() {
        if (!abilityIndex) {
            var document = data();
            abilityIndex = indexSet(document && document.abilities);
        }
        return abilityIndex;
    }

    function itemSet() {
        if (!itemIndex) {
            var document = data();
            itemIndex = indexSet(document && document.items);
        }
        return itemIndex;
    }

    function text(panel) {
        try { return panel && panel.text ? String(panel.text) : ""; } catch (e) { return ""; }
    }

    function byId(root, id) {
        try { return root.FindChildTraverse(id); } catch (e) { return null; }
    }

    function typeOf(panel) {
        try { return panel && panel.GetType ? String(panel.GetType()) : ""; } catch (e) { return ""; }
    }

    function idOf(panel) {
        try { return panel && panel.GetID ? String(panel.GetID()) : ""; } catch (e) { return ""; }
    }

    function hasClass(panel, name) {
        try { return panel && panel.BHasClass ? panel.BHasClass(name) : false; } catch (e) { return false; }
    }

    function children(panel) {
        var result = [];
        if (!panel) return result;
        try {
            var count = panel.GetChildCount ? panel.GetChildCount() : 0;
            for (var i = 0; i < count; i += 1) {
                var child = panel.GetChild(i);
                if (child) result.push(child);
            }
        } catch (e) {}
        if (result.length) return result;
        try {
            var list = panel.Children ? panel.Children() : null;
            if (list) {
                for (var j = 0; j < list.length; j += 1) {
                    if (list[j]) result.push(list[j]);
                }
            }
        } catch (e) {}
        return result;
    }

    function walk(panel, visit) {
        if (!panel) return;
        visit(panel);
        var next = children(panel);
        for (var i = 0; i < next.length; i += 1) walk(next[i], visit);
    }

    function contains(ancestor, node) {
        var current = node;
        while (current) {
            if (current === ancestor) return true;
            current = current.GetParent();
        }
        return false;
    }

    function overlapsHandled(panel, handled) {
        if (!panel || !handled) return false;
        for (var i = 0; i < handled.length; i += 1) {
            if (handled[i] === panel) return true;
            if (contains(panel, handled[i]) || contains(handled[i], panel)) return true;
        }
        return false;
    }

    function inInline(node) {
        var current = node;
        while (current) {
            if (hasClass(current, "ClassicInline")) return true;
            current = current.GetParent();
        }
        return false;
    }

    function activeAncestor(panel) {
        var current = panel ? panel.GetParent() : null;
        while (current) {
            if (hasClass(current, "ClassicTooltipActive")) return current;
            current = current.GetParent();
        }
        return null;
    }

    function contentSignature(root) {
        var parts = [abilityName(root), normalize(text(byId(root, "ModName") || first(root, "ModName")))];
        walk(root, function (node) {
            if (!isLabel(node) || inInline(node)) return;
            if (state.modified.indexOf(node) !== -1) return;
            parts.push(text(node));
        });
        return parts.join("\u0001");
    }

    function isLabel(panel) {
        try { return panel && typeof panel.text === "string"; } catch (e) { return false; }
    }

    function collect(panel, needle) {
        var result = [];
        if (!panel) return result;
        walk(panel, function (node) {
            if (node === panel) return;
            if (hasClass(node, needle) || idOf(node) === needle || typeOf(node) === needle) result.push(node);
        });
        return result;
    }

    function first(panel, needle) {
        var hits = collect(panel, needle);
        return hits.length ? hits[0] : null;
    }

    function labelsIn(panel) {
        var found = [];
        walk(panel, function (node) {
            if (!isLabel(node)) return;
            var value = text(node);
            if (value && found.indexOf(value) === -1) found.push(value);
        });
        return found.join(" ");
    }

    function hasVisibleText(panel, value, hidden) {
        var found = false;
        walk(panel, function (node) {
            if (node === panel || !isLabel(node)) return;
            if (hidden && contains(hidden, node)) return;
            if (node.visible === false) return;
            if (text(node) === value) found = true;
        });
        return found;
    }

    function visibleInContext(panel, value, hidden) {
        var owner = panel;
        for (var depth = 0; depth < 3 && owner; depth += 1) {
            if (hasVisibleText(owner, value, hidden)) return true;
            owner = owner.GetParent();
        }
        return false;
    }

    function contextFor(panel, entity, key, fallback, hidden) {
        var label = clean(entity && entity.labels ? entity.labels[key] : "");
        var native = clean(fallback);
        if (number(native) !== null) native = "";
        if (!label) label = native;
        if (!label) return "";
        if (!visibleInContext(panel, label, hidden)) return label;
        if (native && native !== label && !visibleInContext(panel, native, hidden)) return native;
        return "";
    }

    function valueText(panel) {
        if (!panel) return "";
        var value = text(panel);
        if (value) return value;
        var values = first(panel, "LabelsText");
        if (values) return labelsIn(values) || text(values);
        return labelsIn(panel);
    }

    function isModified(panel) {
        if (!panel) return false;
        if (typeOf(panel) === "CitadelModifiedAttributeLabel") return true;
        var kids = children(panel);
        for (var i = 0; i < kids.length; i += 1) {
            if (hasClass(kids[i], "AttributeContents")) return true;
        }
        return false;
    }

    function number(value) {
        var match = String(value == null ? "" : value).match(/-?\d+(?:\.\d+)?/);
        return match ? match[0] : null;
    }

    function replaceNumber(value, from, to) {
        if (from === null || to === null) return String(value || "");
        var current = String(value || "");
        if (current.indexOf(from) !== -1) return current.replace(from, to);
        var match = current.match(/-?\d+(?:\.\d+)?/);
        if (match) return current.slice(0, match.index) + to + current.slice(match.index + match[0].length);
        return current;
    }

    function sides(currentText, entry) {
        var modern = entry.modern;
        var classic = entry.classic;
        if (modern === null) return { left: "\u2014", right: classic };
        if (classic === null) return { left: modern, right: "\u2014" };
        var textValue = String(currentText || "");
        var modernNumber = number(modern);
        var classicNumber = number(classic);
        if (modernNumber !== null && textValue.indexOf(modernNumber) !== -1) {
            return { left: textValue, right: replaceNumber(textValue, modernNumber, classicNumber) };
        }
        if (classicNumber !== null && textValue.indexOf(classicNumber) !== -1) {
            return { left: replaceNumber(textValue, classicNumber, modernNumber), right: textValue };
        }
        return { left: modern, right: classic };
    }

    function clean(value) {
        return String(value || "").replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").replace(/^\s+|\s+$/g, "");
    }

    function makeLabel(parent, className, value) {
        var label = $.CreatePanel("Label", parent, "");
        if (!label) return null;
        label.AddClass(className);
        label.text = clean(value);
        return label;
    }

    function inline(parent, left, right, name) {
        if (!parent) return null;
        inlineSerial += 1;
        var row = $.CreatePanel("Panel", parent, "ClassicInline_" + inlineSerial);
        if (!row) return null;
        row.AddClass("ClassicInline");
        if (name) makeLabel(row, "ClassicName", name);
        makeLabel(row, "ClassicOld", left);
        makeLabel(row, "ClassicArrow", "\u2192");
        makeLabel(row, "ClassicNew", right);
        state.rows.push(row);
        return row;
    }

    function hide(panel) {
        if (!panel) return;
        if (state.hidden.indexOf(panel) === -1) state.hidden.push(panel);
        try { panel.AddClass("ClassicHidden"); panel.visible = false; } catch (e) {}
    }

    function restoreText() {
        for (var i = 0; i < state.texts.length; i += 1) {
            try { state.texts[i].panel.text = state.texts[i].text; } catch (e) {}
        }
        state.texts = [];
    }

    function setText(panel, value) {
        if (!panel) return;
        if (state.modified.indexOf(panel) === -1) {
            state.texts.push({ panel: panel, text: text(panel) });
            state.modified.push(panel);
        }
        try { panel.text = value; } catch (e) {}
    }

    function clear(root) {
        restoreText();
        for (var i = 0; i < state.rows.length; i += 1) {
            try { state.rows[i].DeleteAsync(0); } catch (e) {}
        }
        state.rows = [];
        for (var j = 0; j < state.hidden.length; j += 1) {
            try { state.hidden[j].visible = true; } catch (e) {}
            try { state.hidden[j].RemoveClass("ClassicHidden"); } catch (e) {}
        }
        state.hidden = [];
        state.modified = [];
        var legacyRows = collect(root, "ClassicCompare");
        for (var k = 0; k < legacyRows.length; k += 1) {
            try { legacyRows[k].DeleteAsync(0); } catch (e) {}
        }
    }

    function propertyFor(entity, label, value) {
        if (!entity || !entity.properties) return null;
        var wanted = normalize(label);
        if (wanted) {
            for (var key in entity.properties) {
                if (!entity.properties.hasOwnProperty(key)) continue;
                if (normalize(entity.labels && entity.labels[key]) === wanted || normalize(key) === wanted) {
                    return { key: key, entry: entity.properties[key] };
                }
            }
        }
        if (wanted === "spirit power") {
            var spirit = entity.properties.TechPower;
            if (spirit) return { key: "TechPower", entry: spirit };
        }
        var current = number(value);
        if (current !== null && !wanted) {
            for (var candidate in entity.properties) {
                if (!entity.properties.hasOwnProperty(candidate)) continue;
                var entry = entity.properties[candidate];
                if (number(entry.modern) === current || number(entry.classic) === current) {
                    return { key: candidate, entry: entry };
                }
            }
        }
        return null;
    }

    function candidateLabel(panel, entity) {
        var candidate = clean(text(panel));
        if (!candidate || number(candidate) !== null) return "";
        if (/^(new|owned|innate|randomized!?|enhanced|corrupted|see details|alt|undo|recommended|modifies|[+\-\u2013\u2014%]+)$/i.test(candidate)) return "";
        if (entity && normalize(candidate) === normalize(entity.name)) return "";
        if (hasClass(panel, "AbilityName") || hasClass(panel, "ModName") || idOf(panel) === "ModName") return "";
        return candidate;
    }

    function nearbyLabel(panel, entity) {
        var inner = [];
        walk(panel, function (node) {
            if (!node || node === panel) return;
            var found = candidateLabel(node, entity);
            if (found && inner.indexOf(found) === -1) inner.push(found);
        });
        if (inner.length) return inner[0];
        var owner = panel;
        for (var depth = 0; depth < 6 && owner; depth += 1) {
            var inside = [];
            var ownKids = children(owner);
            for (var child = 0; child < ownKids.length; child += 1) {
                var inner = candidateLabel(ownKids[child], entity);
                if (inner && inside.indexOf(inner) === -1) inside.push(inner);
            }
            if (inside.length) return inside.slice(0, 2).join(" ");
            var parent = owner.GetParent();
            if (!parent) break;
            var kin = children(parent);
            var origin = -1;
            for (var i = 0; i < kin.length; i += 1) {
                if (kin[i] === owner) { origin = i; break; }
            }
            var parts = [];
            for (var distance = 1; distance < kin.length && parts.length < 2; distance += 1) {
                for (var direction = -1; direction <= 1; direction += 2) {
                    var index = origin + distance * direction;
                    if (index < 0 || index >= kin.length) continue;
                    var candidate = candidateLabel(kin[index], entity);
                    if (candidate && parts.indexOf(candidate) === -1) parts.push(candidate);
                }
            }
            if (parts.length) return parts.join(" ");
            owner = parent;
        }
        return "";
    }

    function keyOf(entity, label, value) {
        var found = propertyFor(entity, label, value);
        return found ? found.key : "";
    }

    function labelFor(panel, root, entity) {
        var label = text(first(panel, "AdditionalText"));
        if (label) return label;
        var owner = panel.GetParent();
        for (var depth = 0; depth < 4 && owner; depth += 1) {
            var type = clean(text(first(owner, "ImportantStatType")));
            var name = clean(text(first(owner, "ImportantStatLabel")));
            label = type && name ? type + " " + name : (type || name);
            label = label
                || text(first(owner, "TierBonusLabel"))
                || text(first(owner, "AbilityPropertyName"))
                || text(first(owner, "StatusEffectPropertyName"));
            if (label) return label;
            owner = owner.GetParent();
        }
        label = nearbyLabel(panel, entity);
        if (label) return label;
        if (byId(root, "CooldownLabel") === panel) return "Cooldown";
        if (byId(root, "ChargeUpLabel") === panel) return "Charge Delay";
        if (byId(root, "TierBonusValue") === panel) return "Tier Bonus";
        return "";
    }

    function valueTarget(panel) {
        if (!panel) return null;
        var direct = text(panel);
        if (direct && number(direct) !== null) return panel;
        var kids = children(panel);
        for (var i = 0; i < kids.length; i += 1) {
            if (!candidateLabel(kids[i], null) && number(valueText(kids[i])) !== null) return kids[i];
        }
        var target = null;
        walk(panel, function (node) {
            if (target || node === panel || !isLabel(node)) return;
            if (number(text(node)) !== null) target = node;
        });
        return target || panel;
    }

    function nativeValueLeaf(panel, entry) {
        var wanted = [number(entry.classic), number(entry.modern)];
        var leaves = [];
        walk(panel, function (node) {
            if (node === panel || !isLabel(node)) return;
            var value = text(node);
            if (!value || number(value) === null) return;
            leaves.push(node);
        });
        for (var w = 0; w < wanted.length; w += 1) {
            if (wanted[w] === null) continue;
            for (var i = 0; i < leaves.length; i += 1) {
                if (number(text(leaves[i])) === wanted[w]) return leaves[i];
            }
        }
        return leaves.length ? leaves[0] : null;
    }

    function comparisonText(leafText, entry) {
        var left = entry.modern === null ? "\u2014" : String(entry.modern).replace(/^\+/, "");
        var right = entry.classic === null ? "\u2014" : String(entry.classic).replace(/^\+/, "");
        return left + "\u2192" + right;
    }

    function leechValue(panel, label, entity) {
        var current = valueText(panel);
        var found = propertyFor(entity, label, current);
        if (!found) return false;
        var leaf = nativeValueLeaf(panel, found.entry);
        if (!leaf) return false;
        setText(leaf, comparisonText(text(leaf), found.entry));
        try { leaf.AddClass("ClassicValueCompare"); } catch (e) {}
        return true;
    }

    function replaceValue(panel, label, entity, kind, container, handled) {
        if (!panel || !entity || !entity.properties) return false;
        if (overlapsHandled(panel, handled)) return false;
        var current = valueText(panel);
        if (!current) return false;
        var found = propertyFor(entity, label, current);
        if (!found) return false;
        if (kind === "n" && entity.name === "Leech" && leechValue(panel, label, entity)) return true;
        var pair = sides(current, found.entry);
        var target = valueTarget(panel);
        if (!target) return false;
        if (kind === "n") {
            var wanted = clean(label);
            var labelNode = null;
            if (wanted) {
                var scope = panel;
                for (var sd = 0; sd < 8 && scope && !labelNode; sd += 1) {
                    walk(scope, function (node) {
                        if (labelNode || !isLabel(node)) return;
                        if (clean(text(node)) === wanted) labelNode = node;
                    });
                    scope = scope.GetParent();
                }
            }
            if (labelNode) {
                setText(labelNode, clean(text(labelNode)) + " " + pair.left + "\u2192" + pair.right);
                labelNode.AddClass("ClassicLabelCompare");
                if (!contains(target, labelNode)) {
                    hide(target);
                } else {
                    var nested = collect(target, "LabelsText");
                    for (var nl = 0; nl < nested.length; nl += 1) {
                        if (number(text(nested[nl])) !== null) hide(nested[nl]);
                    }
                }
                return true;
            }
            var labels = isLabel(target) ? [target] : collect(target, "LabelsText");
            var numeric = [];
            for (var n = 0; n < labels.length; n += 1) {
                if (number(text(labels[n])) !== null) numeric.push(labels[n]);
            }
            if (!numeric.length && isLabel(target) && number(text(target)) !== null) numeric.push(target);
            if (!numeric.length) return false;
            var holder = numeric[0].GetParent();
            if (!holder) return false;
            var name = contextFor(panel, entity, found.key, label, panel);
            if (name) {
                var context = makeLabel(holder, "ClassicName", name);
                if (context) state.rows.push(context);
            }
            hide(numeric[0]);
            for (var extra = 1; extra < numeric.length; extra += 1) hide(numeric[extra]);
            var replacement = $.CreatePanel("Label", holder, "");
            if (!replacement) return false;
            replacement.AddClass("ClassicInlineValue");
            replacement.text = pair.left + "\u2192" + pair.right;
            state.rows.push(replacement);
            return true;
        }
        var name = contextFor(panel, entity, found.key, label, panel);
        var parent = container || target.GetParent() || panel.GetParent();
        if (!parent) return false;
        hide(target);
        inline(parent, pair.left, pair.right, name);
        return true;
    }

    function abilityName(root) {
        var node = byId(root, "AbilityName") || first(root, "AbilityName") || first(root, "AbilityNameLabel");
        return normalize(text(node));
    }

    function ability(root) {
        var name = abilityName(root);
        var collection = abilitySet();
        return name && collection[name] ? collection[name] : null;
    }

    function item(root) {
        var name = normalize(text(byId(root, "ModName") || first(root, "ModName")));
        var collection = itemSet();
        return name && collection[name] ? collection[name] : null;
    }

    function header(root, entity, handled) {
        var matched = {};
        for (var i = 0; i < headerIds.length; i += 1) {
            var id = headerIds[i];
            var panel = byId(root, id);
            if (!panel || !entity.properties || !entity.properties[id]) continue;
            var nodes = collect(panel, "CitadelModifiedAttributeLabel");
            var nested = collect(panel, "LabelsText");
            for (var n = 0; n < nested.length; n += 1) {
                if (nodes.indexOf(nested[n]) === -1) nodes.push(nested[n]);
            }
            var plain = collect(panel, "Label");
            for (var p = 0; p < plain.length; p += 1) {
                if (number(text(plain[p])) !== null && nodes.indexOf(plain[p]) === -1) nodes.push(plain[p]);
            }
            if (!nodes.length && text(panel)) nodes.push(panel);
            for (var j = 0; j < nodes.length; j += 1) {
                if (handled.indexOf(nodes[j]) !== -1) continue;
                var container = nodes[j] === panel ? panel.GetParent() : panel;
                if (replaceValue(nodes[j], id, entity, "h", container, handled)) {
                    handled.push(nodes[j]);
                    matched[id] = true;
                    break;
                }
            }
        }
        return matched;
    }

    function abilityProperties(root, entity, handled) {
        var names = collect(root, "AbilityPropertyName");
        var alternate = collect(root, "StatusEffectPropertyName");
        for (var a = 0; a < alternate.length; a += 1) names.push(alternate[a]);
        var matched = {};
        for (var i = 0; i < names.length; i += 1) {
            var name = names[i];
            var label = text(name);
            var parent = name.GetParent();
            if (!parent) continue;
            var current = first(parent, "CurrentValue");
            var base = first(parent, "BaseValue");
            var node = current || base;
            if (!node || overlapsHandled(node, handled)) continue;
            if (replaceValue(node, label, entity, "p", node.GetParent() || parent, handled)) {
                handled.push(node);
                matched[keyOf(entity, label, valueText(node))] = true;
            }
        }
        return matched;
    }

    function addPanel(list, panel, parentList) {
        if (!panel || list.indexOf(panel) !== -1) return;
        var parent = panel.GetParent();
        if (parentList && parent && parentList.indexOf(parent) !== -1) return;
        list.push(panel);
    }

    function probeFlags(panel) {
        var names = ["LabelsText", "CitadelModifiedAttributeLabel", "AdditionalText", "ImportantStatValue", "ImportantStatBox", "ImportantStatContent", "ImportantStatImageValueContainer", "ImportantStatType", "ImportantStatLabel", "LeftRightFlow", "TopBottomFlow", "prop_healing", "prop_health", "prop_tech_damage", "AttributeContents", "CitadelItemStat", "ClassicInline", "ClassicOld", "ClassicNew"];
        var found = [];
        for (var i = 0; i < names.length; i += 1) {
            if (hasClass(panel, names[i])) found.push(names[i]);
        }
        return found.join(",");
    }

    function probeDepth(node) {
        var depth = 0;
        var current = node;
        while (current && depth < 20) { depth += 1; current = current.GetParent(); }
        return depth;
    }

    function probePath(node) {
        var parts = [];
        var current = node;
        while (current) {
            var parent = current.GetParent();
            if (!parent) break;
            parts.unshift(children(parent).indexOf(current));
            current = parent;
        }
        return parts.join(".");
    }

    function probeVisible(node) {
        try { return String(node.visible); } catch (e) { return "?"; }
    }

    function probeTree(root) {
        var index = 0;
        walk(root, function (node) {
            index += 1;
            var direct = text(node);
            var parent = node.GetParent();
            if (!direct && index > 24) return;
            $.Msg("[CLASSIC_PROBE_NODE " + index + " d=" + probeDepth(node) + " p=" + probePath(node) + " v=" + probeVisible(node) + "] type=" + typeOf(node) + " id=" + idOf(node) + " text=" + direct + " value=" + valueText(node) + " parent=" + (parent ? typeOf(parent) + "/" + text(parent) : "") + " classes=" + probeFlags(node));
        });
    }

    function probeNative(root, entity, panels) {
        if (!entity || entity.name !== "Leech") return;
        $.Msg("[CLASSIC_PROBE_BEGIN] entity=" + entity.name + " panels=" + panels.length + " rootText=" + text(root));
        for (var i = 0; i < panels.length; i += 1) {
            var panel = panels[i];
            var label = labelFor(panel, root, entity);
            var current = valueText(panel);
            var chain = [];
            var node = panel;
            for (var depth = 0; depth < 7 && node; depth += 1) {
                chain.push(depth + ":" + text(node) + "{" + probeFlags(node) + "}");
                node = node.GetParent();
            }
            $.Msg("[CLASSIC_PROBE_ROW " + i + " p=" + probePath(panel) + " v=" + probeVisible(panel) + "] value=" + current + " label=" + label + " found=" + (!!propertyFor(entity, label, current)) + " chain=" + chain.join(" <- "));
        }
        probeTree(root);
        $.Msg("[CLASSIC_PROBE_END]");
    }

    function nativeValues(root, entity, handled) {
        var panels = collect(root, "CitadelModifiedAttributeLabel");
        walk(root, function (node) {
            if (node !== root && isModified(node)) addPanel(panels, node, panels);
        });
        var additional = collect(root, "AdditionalText");
        for (var a = 0; a < additional.length; a += 1) {
            addPanel(panels, additional[a].GetParent(), panels);
        }
        var boxes = collect(root, "ImportantStatBox");
        for (var b = 0; b < boxes.length; b += 1) {
            addPanel(panels, byId(boxes[b], "ImportantStatValue"), panels);
        }
        probeNative(root, entity, panels);
        for (var i = 0; i < panels.length; i += 1) {
            var panel = panels[i];
            if (overlapsHandled(panel, handled)) continue;
            var label = labelFor(panel, root, entity);
            if (replaceValue(panel, label, entity, "n", null, handled)) handled.push(panel);
        }
    }

    function strike(value) {
        var output = "";
        var textValue = String(value || "");
        for (var i = 0; i < textValue.length; i += 1) {
            output += textValue.charAt(i) + "\u0336";
        }
        return output;
    }

    function probeUpgrades(root, entity) {
        if (!entity || entity.name !== "Bullet Dance") return;
        if (typeof $.Msg !== "function") return;
        var cards = collect(root, "abilityUpgrade");
        $.Msg("[CLASSIC_PROBE_UPGRADES] cards=" + cards.length + " data=" + (entity.upgrades ? entity.upgrades.length : "none"));
        for (var i = 0; i < cards.length; i += 1) {
            var card = cards[i];
            var desc = byId(card, "upgradeDesc") || first(card, "upgradeDesc");
            var texts = [];
            walk(card, function (node) {
                var value = text(node);
                if (value) texts.push(value);
            });
            $.Msg("[CLASSIC_PROBE_UPGRADE " + i + "] desc=" + (desc ? text(desc) : "MISSING") + " type=" + typeOf(card) + " text=" + text(card) + " all=" + texts.join(" | "));
        }
    }

    function upgrades(root, entity) {
        var cards = collect(root, "abilityUpgrade");
        if (!entity.upgrades) return;
        for (var i = 0; i < cards.length; i += 1) {
            var card = cards[i];
            var changed = [];
            for (var j = 0; j < entity.upgrades.length; j += 1) {
                if (entity.upgrades[j].tier === i) changed.push(entity.upgrades[j]);
            }
            if (!changed.length) continue;
            var desc = byId(card, "upgradeDesc") || first(card, "upgradeDesc");
            if (!desc) continue;
            if (text(desc).indexOf("\u2192") !== -1) continue;
            var modern = [];
            var classic = [];
            for (var k = 0; k < changed.length; k += 1) {
                modern.push(changed[k].modern_text);
                classic.push(changed[k].classic_text);
            }
            var modernText = modern.join(" / ");
            var classicText = classic.join(" / ");
            if (modernText === classicText) continue;
            setText(desc, strike(modernText) + " \u2192 " + classicText);
        }
    }

    function refresh(root) {
        var signature = contentSignature(root);
        if (signature === state.signature) {
            state.pending = null;
            return;
        }
        if (state.signature !== null) {
            if (signature !== state.pending) {
                state.pending = signature;
                return;
            }
        }
        clear(root);
        var badge = byId(root, "ClassicMsg");
        if (badge) badge.visible = false;
        var abilityData = ability(root);
        if (abilityData) {
            var handled = [];
            header(root, abilityData, handled);
            abilityProperties(root, abilityData, handled);
            nativeValues(root, abilityData, handled);
            probeUpgrades(root, abilityData);
            upgrades(root, abilityData);
        } else {
            var itemData = item(root);
            if (itemData) {
                nativeValues(root, itemData, []);
            }
        }
        state.pending = null;
        state.signature = contentSignature(root);
    }

    function start() {
        var root = $.GetContextPanel();
        if (!root) return;
        try {
            if (root.BHasClass("ClassicTooltipActive") || activeAncestor(root)) return;
            root.AddClass("ClassicTooltipActive");
        } catch (e) {}
        function tick() {
            if (activeAncestor(root)) {
                try { clear(root); } catch (e) {}
                return;
            }
            try { refresh(root); } catch (e) {}
            try { $.Schedule(0.25, tick); } catch (e) {}
        }
        try { $.Schedule(0, tick); } catch (e) { tick(); }
    }

    start();
})();
