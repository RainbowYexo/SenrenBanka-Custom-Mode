"""Unified validator matching docs/STORY_SCHEMA.md and engine/StoryEngine.tjs."""
from __future__ import annotations

from collections import Counter, deque
from typing import Any

from .config import is_unsafe_rel_path

VALID_COMMANDS = {
    "label", "set", "if", "jump", "choice", "end",
    "background", "character", "expression",
    "say", "narrate",
    "audio", "sound", "voice",
    "wait", "transition", "kag",
}

EDITOR_POLLUTION_KEYS = {
    "position", "connections", "collapsed", "editorMeta", "editorColor", "note",
    "breakpoints", "previewUrl", "previewToken",
}

VALID_SET_OPS = {"=", "+=", "-=", "*=", "/=", "toggle"}
VALID_COND_OPS = {"==", "!=", ">", ">=", "<", "<=", "contains", "exists", "truthy", "falsy"}
WAIT_OR_BLOCKING_TYPES = {"say", "narrate", "choice", "wait", "end"}


def _diag(
    severity: str,
    code: str,
    message: str,
    node_index: int | None = None,
    node_id: str = "",
    field: str = "",
) -> dict[str, Any]:
    return {
        "severity": severity,
        "code": code,
        "message": message,
        "nodeIndex": node_index,
        "nodeId": node_id,
        "field": field,
    }


def _validate_condition(
    cond: Any,
    errors: list[dict[str, Any]],
    warnings: list[dict[str, Any]],
    idx: int,
    nid: str,
    field: str,
) -> None:
    if not isinstance(cond, dict):
        errors.append(_diag("error", "INVALID_CONDITION", "条件表达式必须是对象", idx, nid, field))
        return
    if "all" in cond:
        if not isinstance(cond["all"], list):
            errors.append(_diag("error", "INVALID_CONDITION", "all 条件必须是数组", idx, nid, f"{field}.all"))
        else:
            for j, sub in enumerate(cond["all"]):
                _validate_condition(sub, errors, warnings, idx, nid, f"{field}.all[{j}]")
        return
    if "any" in cond:
        if not isinstance(cond["any"], list):
            errors.append(_diag("error", "INVALID_CONDITION", "any 条件必须是数组", idx, nid, f"{field}.any"))
        else:
            for j, sub in enumerate(cond["any"]):
                _validate_condition(sub, errors, warnings, idx, nid, f"{field}.any[{j}]")
        return
    if "not" in cond:
        _validate_condition(cond["not"], errors, warnings, idx, nid, f"{field}.not")
        return

    vname = cond.get("var")
    if vname is not None and (not isinstance(vname, str) or not vname.strip()):
        errors.append(_diag("error", "INVALID_VAR_NAME", "条件变量名必须为非空字符串", idx, nid, f"{field}.var"))
    op = cond.get("op", "==")
    if op not in VALID_COND_OPS:
        errors.append(_diag("error", "INVALID_COND_OP", f"不支持的条件运算符: {op}", idx, nid, f"{field}.op"))
    scope = cond.get("scope", "local")
    if scope not in ("local", "global"):
        warnings.append(_diag("warning", "UNKNOWN_SCOPE", f"非常规变量作用域: {scope}", idx, nid, f"{field}.scope"))


def _check_asset_ref(
    src: Any,
    source_kind: str,
    idx: int,
    nid: str,
    field: str,
    catalog_index: dict[str, dict[str, Any]] | None,
    errors: list[dict[str, Any]],
    warnings: list[dict[str, Any]],
    asset_refs: list[dict[str, Any]],
    unlock_all_original: bool = False,
    verified_paths: set[str] | None = None,
) -> None:
    if not isinstance(src, str) or not src.strip():
        return
    if is_unsafe_rel_path(src):
        errors.append(_diag("error", "UNSAFE_PATH", f"非法资源路径（禁止 ..、盘符或绝对路径）: {src}", idx, nid, field))
        return

    ref_info: dict[str, Any] = {
        "nodeIndex": idx,
        "nodeId": nid,
        "field": field,
        "source": source_kind,
        "path": src,
        "verificationStatus": "custom_external" if source_kind != "original" else "unknown",
        "assetType": None,
        "assetId": None,
    }
    if source_kind == "original" and catalog_index is not None:
        norm = src.replace("\\", "/")
        entry = catalog_index.get(norm)
        if entry is None:
            warnings.append(
                _diag("warning", "UNKNOWN_ORIGINAL_ASSET", f"原版素材未出现在目录索引中: {src}", idx, nid, field)
            )
            ref_info["verificationStatus"] = "not_indexed"
        else:
            status = entry.get("verificationStatus", "metadata_only")
            is_unlocked = bool(unlock_all_original) or (bool(verified_paths) and norm in verified_paths)
            ref_info["verificationStatus"] = "official_verified" if is_unlocked and status == "metadata_only" else status
            ref_info["assetType"] = entry.get("assetType")
            ref_info["assetId"] = entry.get("assetId")
            if status == "metadata_only" and not is_unlocked:
                warnings.append(
                    _diag("warning", "ASSET_METADATA_ONLY", f"素材仅索引未实机验证 (metadata_only): {src}", idx, nid, field)
                )
    asset_refs.append(ref_info)


def validate_story(
    story_data: Any,
    catalog_index: dict[str, dict[str, Any]] | None = None,
    unlock_all_original: bool = False,
    verified_paths: set[str] | None = None,
) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    asset_refs: list[dict[str, Any]] = []

    if not isinstance(story_data, dict):
        errors.append(_diag("error", "INVALID_ROOT", "story.json 顶层必须是 JSON 对象"))
        return _pack(errors, warnings, 0, 0, 0, 0, asset_refs)

    if story_data.get("schemaVersion") != 1:
        errors.append(
            _diag("error", "INVALID_SCHEMA_VERSION", f"schemaVersion 必须为 1，当前为: {story_data.get('schemaVersion')!r}", field="schemaVersion")
        )

    sid = story_data.get("id")
    if not isinstance(sid, str) or not sid.strip():
        errors.append(_diag("error", "MISSING_STORY_ID", "缺少有效的顶层 id 字段", field="id"))

    script = story_data.get("script")
    if not isinstance(script, list):
        errors.append(_diag("error", "MISSING_SCRIPT", "script 字段必须是指令数组", field="script"))
        return _pack(errors, warnings, 0, 0, len(story_data.get("variables") or {}), len(story_data.get("characters") or {}), asset_refs)

    variables = story_data.get("variables") if isinstance(story_data.get("variables"), dict) else {}
    characters = story_data.get("characters") if isinstance(story_data.get("characters"), dict) else {}

    # Pass 1: index labels & node IDs, check editor pollution
    label_index: dict[str, int] = {}
    node_id_counts: Counter[str] = Counter()
    for idx, node in enumerate(script):
        if not isinstance(node, dict):
            errors.append(_diag("error", "INVALID_NODE", f"节点[{idx}] 不是对象", idx))
            continue
        nid = node.get("id", "") if isinstance(node.get("id"), str) else ""
        if nid:
            node_id_counts[nid] += 1
        for bad_key in EDITOR_POLLUTION_KEYS:
            if bad_key in node:
                errors.append(
                    _diag(
                        "error",
                        "EDITOR_KEY_POLLUTION",
                        f"节点包含仅限 story.editor.json 使用的编辑器字段: '{bad_key}'",
                        idx,
                        nid,
                        bad_key,
                    )
                )
        if node.get("type") == "label" and isinstance(node.get("name"), str) and node["name"].strip():
            lname = node["name"]
            if lname in label_index:
                errors.append(_diag("error", "DUPLICATE_LABEL", f"重复标签名: '{lname}'", idx, nid, "name"))
            else:
                label_index[lname] = idx
        if isinstance(node.get("label"), str) and node["label"].strip():
            lname2 = node["label"]
            if lname2 in label_index:
                errors.append(_diag("error", "DUPLICATE_LABEL", f"重复标签名: '{lname2}'", idx, nid, "label"))
            else:
                label_index[lname2] = idx

    for nid, cnt in node_id_counts.items():
        if cnt > 1:
            errors.append(_diag("error", "DUPLICATE_NODE_ID", f"节点 ID 重复 ({cnt} 次): '{nid}'", node_id=nid, field="id"))

    # Entry point check
    start_label = story_data.get("startLabel", "")
    entry_idx = 0
    if isinstance(start_label, str) and start_label.strip():
        if start_label in label_index:
            entry_idx = label_index[start_label]
        else:
            errors.append(_diag("error", "MISSING_START_LABEL", f"startLabel '{start_label}' 未定义", field="startLabel"))
    elif len(script) == 0:
        warnings.append(_diag("warning", "EMPTY_SCRIPT", "script 为空，没有可执行的剧情节点"))

    # Pass 2: validate each node + build control-flow adjacency graph
    edges: dict[int, list[int]] = {i: [] for i in range(len(script))}

    def add_target_edge(src_idx: int, target_label: Any, nid: str, field: str, required: bool = False) -> None:
        if target_label is None or target_label == "":
            if required:
                errors.append(_diag("error", "MISSING_TARGET", "缺少跳转目标标签", src_idx, nid, field))
            return
        if not isinstance(target_label, str):
            errors.append(_diag("error", "INVALID_TARGET", "跳转目标必须是字符串", src_idx, nid, field))
            return
        if target_label not in label_index:
            errors.append(_diag("error", "MISSING_TARGET_LABEL", f"目标标签不存在: '{target_label}'", src_idx, nid, field))
        else:
            edges[src_idx].append(label_index[target_label])

    for idx, node in enumerate(script):
        if not isinstance(node, dict):
            continue
        nid = node.get("id", "") if isinstance(node.get("id"), str) else ""
        ntype = node.get("type")
        if not isinstance(ntype, str) or ntype not in VALID_COMMANDS:
            errors.append(_diag("error", "UNKNOWN_COMMAND", f"未知指令类型: {ntype!r}", idx, nid, "type"))
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)
            continue

        if ntype == "label":
            if not isinstance(node.get("name"), str) or not node["name"].strip():
                errors.append(_diag("error", "MISSING_LABEL_NAME", "label 指令缺少 name 字段", idx, nid, "name"))
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

        elif ntype == "set":
            vname = node.get("var")
            if not isinstance(vname, str) or not vname.strip():
                errors.append(_diag("error", "MISSING_VAR", "set 指令缺少 var 变量名", idx, nid, "var"))
            op = node.get("op", "=")
            if op not in VALID_SET_OPS:
                errors.append(_diag("error", "INVALID_SET_OP", f"不支持的赋值运算符: {op}", idx, nid, "op"))
            if op == "/=" and node.get("value") == 0 and not node.get("valueVar"):
                errors.append(_diag("error", "DIV_BY_ZERO", "set /= 除数不能为 0", idx, nid, "value"))
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

        elif ntype == "jump":
            add_target_edge(idx, node.get("target"), nid, "target", required=True)

        elif ntype == "if":
            branches = node.get("branches")
            if isinstance(branches, list):
                for bi, br in enumerate(branches):
                    if not isinstance(br, dict):
                        errors.append(_diag("error", "INVALID_BRANCH", f"if.branches[{bi}] 必须是对象", idx, nid, f"branches[{bi}]"))
                        continue
                    cond_obj = br.get("condition") if isinstance(br.get("condition"), dict) else br
                    _validate_condition(cond_obj, errors, warnings, idx, nid, f"branches[{bi}].condition")
                    if br.get("target"):
                        add_target_edge(idx, br.get("target"), nid, f"branches[{bi}].target")
                    elif idx + 1 < len(script):
                        edges[idx].append(idx + 1)
                def_t = node.get("defaultTarget") or node.get("elseTarget")
                if def_t:
                    add_target_edge(idx, def_t, nid, "defaultTarget")
                elif idx + 1 < len(script):
                    edges[idx].append(idx + 1)
            else:
                cond_obj = node.get("condition") if isinstance(node.get("condition"), dict) else node
                _validate_condition(cond_obj, errors, warnings, idx, nid, "condition")
                then_t = node.get("thenTarget")
                else_t = node.get("elseTarget") or node.get("defaultTarget")
                if then_t:
                    add_target_edge(idx, then_t, nid, "thenTarget")
                elif idx + 1 < len(script):
                    edges[idx].append(idx + 1)
                if else_t:
                    add_target_edge(idx, else_t, nid, "elseTarget")
                elif idx + 1 < len(script):
                    edges[idx].append(idx + 1)

        elif ntype == "choice":
            opts = node.get("options")
            if not isinstance(opts, list) or len(opts) == 0:
                errors.append(_diag("error", "EMPTY_CHOICE", "choice 指令必须包含非空 options 数组", idx, nid, "options"))
            else:
                for oi, opt in enumerate(opts):
                    if not isinstance(opt, dict):
                        errors.append(_diag("error", "INVALID_OPTION", f"options[{oi}] 必须是对象", idx, nid, f"options[{oi}]"))
                        continue
                    if not isinstance(opt.get("text"), str) or not opt["text"].strip():
                        errors.append(_diag("error", "EMPTY_OPTION_TEXT", f"options[{oi}] 缺少显示文本", idx, nid, f"options[{oi}].text"))
                    if isinstance(opt.get("condition"), dict):
                        _validate_condition(opt["condition"], errors, warnings, idx, nid, f"options[{oi}].condition")
                    if isinstance(opt.get("lockCondition"), dict):
                        _validate_condition(opt["lockCondition"], errors, warnings, idx, nid, f"options[{oi}].lockCondition")
                    if opt.get("target"):
                        add_target_edge(idx, opt.get("target"), nid, f"options[{oi}].target")
                    elif idx + 1 < len(script):
                        edges[idx].append(idx + 1)
            if node.get("allowCancel") and node.get("cancelTarget"):
                add_target_edge(idx, node.get("cancelTarget"), nid, "cancelTarget")

        elif ntype == "end":
            pass  # terminal node

        elif ntype == "say":
            if not isinstance(node.get("text"), str):
                errors.append(_diag("error", "MISSING_TEXT", "say 指令缺少 text 字符串", idx, nid, "text"))
            cid = node.get("charId")
            if isinstance(cid, str) and cid and characters and cid not in characters:
                warnings.append(_diag("warning", "UNKNOWN_CHAR", f"charId '{cid}' 未在 characters 中定义", idx, nid, "charId"))
            if node.get("voice"):
                _check_asset_ref(node.get("voice"), node.get("voiceSource", "original"), idx, nid, "voice", catalog_index, errors, warnings, asset_refs, unlock_all_original, verified_paths)
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

        elif ntype == "narrate":
            if not isinstance(node.get("text"), str):
                errors.append(_diag("error", "MISSING_TEXT", "narrate 指令缺少 text 字符串", idx, nid, "text"))
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

        elif ntype == "background":
            src = node.get("src")
            color = node.get("color")
            if not src and not color:
                errors.append(_diag("error", "MISSING_BG_SRC", "background 指令需要 src 或 color", idx, nid, "src"))
            if src:
                _check_asset_ref(src, node.get("source", "custom"), idx, nid, "src", catalog_index, errors, warnings, asset_refs, unlock_all_original, verified_paths)
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

        elif ntype == "character":
            action = node.get("action", "show")
            if action != "clearAll":
                cid = node.get("charId") or node.get("id")
                if not isinstance(cid, str) or not cid.strip():
                    errors.append(_diag("error", "MISSING_CHAR_ID", "character 指令缺少 charId", idx, nid, "charId"))
                elif characters and cid not in characters:
                    warnings.append(_diag("warning", "UNKNOWN_CHAR", f"charId '{cid}' 未在 characters 中定义", idx, nid, "charId"))
                if node.get("src") or node.get("image"):
                    _check_asset_ref(node.get("src") or node.get("image"), node.get("source", "custom"), idx, nid, "src", catalog_index, errors, warnings, asset_refs, unlock_all_original, verified_paths)
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

        elif ntype == "expression":
            cid = node.get("charId") or node.get("id")
            if not isinstance(cid, str) or not cid.strip():
                errors.append(_diag("error", "MISSING_CHAR_ID", "expression 指令缺少 charId", idx, nid, "charId"))
            elif characters and cid not in characters:
                warnings.append(_diag("warning", "UNKNOWN_CHAR", f"charId '{cid}' 未在 characters 中定义", idx, nid, "charId"))
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

        elif ntype in ("audio", "sound", "voice"):
            action = node.get("action", "play")
            if action == "play":
                src = node.get("src")
                if not isinstance(src, str) or not src.strip():
                    errors.append(_diag("error", "MISSING_AUDIO_SRC", f"{ntype} play 指令缺少 src", idx, nid, "src"))
                else:
                    _check_asset_ref(src, node.get("source", "original"), idx, nid, "src", catalog_index, errors, warnings, asset_refs, unlock_all_original, verified_paths)
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

        elif ntype == "transition":
            if node.get("src"):
                _check_asset_ref(node.get("src"), node.get("source", "custom"), idx, nid, "src", catalog_index, errors, warnings, asset_refs, unlock_all_original, verified_paths)
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

        elif ntype in ("wait", "kag"):
            if idx + 1 < len(script):
                edges[idx].append(idx + 1)

    # Pass 3: reachability check from entry_idx
    if script:
        reachable: set[int] = set()
        q: deque[int] = deque([entry_idx])
        reachable.add(entry_idx)
        while q:
            u = q.popleft()
            for v in edges.get(u, []):
                if v not in reachable:
                    reachable.add(v)
                    q.append(v)
        for idx, node in enumerate(script):
            if idx not in reachable and isinstance(node, dict):
                nid = node.get("id", "") if isinstance(node.get("id"), str) else ""
                warnings.append(_diag("warning", "UNREACHABLE_NODE", f"节点[{idx}] ({node.get('type')}) 从入口不可达", idx, nid))

    # Pass 4: tight non-blocking cycle check (potential infinite loop)
    state: dict[int, int] = {}  # 0/absent=unvisited, 1=visiting, 2=done
    reported_cycles: set[int] = set()

    def dfs_tight(u: int) -> None:
        node = script[u]
        if not isinstance(node, dict) or node.get("type") in WAIT_OR_BLOCKING_TYPES:
            return
        state[u] = 1
        for v in edges.get(u, []):
            vnode = script[v] if 0 <= v < len(script) else None
            if not isinstance(vnode, dict) or vnode.get("type") in WAIT_OR_BLOCKING_TYPES:
                continue
            st = state.get(v, 0)
            if st == 1 and v not in reported_cycles:
                reported_cycles.add(v)
                nid = vnode.get("id", "") if isinstance(vnode.get("id"), str) else ""
                warnings.append(_diag("warning", "TIGHT_LOOP", f"检测到不含等待/对话的可能死循环 (目标节点[{v}])", v, nid))
            elif st == 0:
                dfs_tight(v)
        state[u] = 2

    for i in range(len(script)):
        if state.get(i, 0) == 0:
            dfs_tight(i)

    return _pack(errors, warnings, len(script), len(label_index), len(variables), len(characters), asset_refs)


def _pack(
    errors: list[dict[str, Any]],
    warnings: list[dict[str, Any]],
    node_count: int,
    label_count: int,
    var_count: int,
    char_count: int,
    asset_refs: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "ok": len(errors) == 0,
        "errorCount": len(errors),
        "warningCount": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "nodeCount": node_count,
            "labelCount": label_count,
            "variableCount": var_count,
            "characterCount": char_count,
            "assetRefCount": len(asset_refs),
            "assetRefs": asset_refs,
        },
    }
