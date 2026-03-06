"""Agent-specific evaluation metrics — trajectory, tool accuracy, data flow."""

from __future__ import annotations


def _lcs_length(a: list[str], b: list[str]) -> int:
    """Longest common subsequence length between two sequences."""
    m, n = len(a), len(b)
    if m == 0 or n == 0:
        return 0
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if a[i - 1] == b[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])
    return dp[m][n]


def _extract_tool_names(tools: list[dict]) -> list[str]:
    """Extract tool names from a list of tool call dicts."""
    return [
        t if isinstance(t, str) else t.get("name", "")
        for t in tools
    ]


def compute_trajectory_order(
    expected_tools: list[dict] | None,
    actual_tools: list[dict],
) -> float:
    """LCS-based ordering score: how well actual tool order matches expected."""
    if not expected_tools or not actual_tools:
        return 0.0
    expected_names = _extract_tool_names(expected_tools)
    actual_names = _extract_tool_names(actual_tools)
    lcs_len = _lcs_length(expected_names, actual_names)
    return lcs_len / max(len(expected_names), 1)


def compute_trajectory_efficiency(
    expected_tools: list[dict] | None,
    actual_tools: list[dict],
) -> float:
    """Penalize extra tool calls beyond what was expected."""
    if not expected_tools:
        return 1.0 if not actual_tools else 0.5
    extra = max(0, len(actual_tools) - len(expected_tools))
    return 1.0 / (1.0 + 0.2 * extra)


def compute_data_flow(actual_tools: list[dict]) -> float:
    """Check if tool outputs chain into subsequent tool inputs."""
    if len(actual_tools) < 2:
        return 1.0

    chained = 0
    total_pairs = len(actual_tools) - 1

    for i in range(total_pairs):
        prev_result = actual_tools[i].get("result", "")
        next_args = actual_tools[i + 1].get("args", {})

        if not prev_result or not next_args:
            continue

        prev_str = str(prev_result).lower()
        for v in next_args.values():
            if str(v).lower() in prev_str or prev_str in str(v).lower():
                chained += 1
                break

    return chained / max(total_pairs, 1)


def compute_tool_accuracy(
    expected_tools: list[dict] | None,
    actual_tools: list[dict],
    strict_args: bool = False,
    arg_weight: float = 0.3,
) -> dict[str, float]:
    """Compare expected vs actual tool calls.

    Returns dict with tool_accuracy, precision, recall, and optionally arg_accuracy.
    """
    if not expected_tools:
        if not actual_tools:
            return {"tool_accuracy": 1.0, "precision": 1.0, "recall": 1.0}
        return {"tool_accuracy": 0.0, "precision": 0.0, "recall": 1.0}

    expected_names = _extract_tool_names(expected_tools)
    actual_names = _extract_tool_names(actual_tools)

    expected_set = set(expected_names)
    actual_set = set(actual_names)

    tp = len(expected_set & actual_set)
    fp = len(actual_set - expected_set)
    fn = len(expected_set - actual_set)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    name_accuracy = 1.0 if expected_set == actual_set else 0.0

    result = {
        "tool_accuracy": name_accuracy,
        "precision": precision,
        "recall": recall,
    }

    if strict_args and expected_tools and actual_tools:
        arg_score = _compute_arg_accuracy(expected_tools, actual_tools)
        result["arg_accuracy"] = arg_score
        # Blend: (1 - w) * name_f1 + w * arg_accuracy
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        result["tool_accuracy"] = (1 - arg_weight) * f1 + arg_weight * arg_score

    return result


def _compute_arg_accuracy(
    expected_tools: list[dict],
    actual_tools: list[dict],
) -> float:
    """Match expected tool args against actual tool args."""
    if not expected_tools:
        return 1.0

    # Build lookup: name -> args for expected
    expected_by_name: dict[str, dict] = {}
    for t in expected_tools:
        if isinstance(t, dict) and "name" in t:
            expected_by_name[t["name"]] = t.get("args", {})

    actual_by_name: dict[str, dict] = {}
    for t in actual_tools:
        if isinstance(t, dict) and "name" in t:
            actual_by_name[t["name"]] = t.get("args", {})

    if not expected_by_name:
        return 1.0

    scores = []
    for name, exp_args in expected_by_name.items():
        if name not in actual_by_name:
            scores.append(0.0)
            continue
        act_args = actual_by_name[name]
        if not exp_args:
            scores.append(1.0)
            continue
        matched = sum(
            1 for k, v in exp_args.items()
            if str(act_args.get(k, "")).lower() == str(v).lower()
        )
        scores.append(matched / len(exp_args))

    return sum(scores) / len(scores) if scores else 1.0


def compute_agent_metrics(
    expected_tools: list[dict] | None,
    actual_tools: list[dict],
    strict_args: bool = False,
) -> dict[str, float]:
    """Compute all agent-specific metrics in one call.

    Returns dict with: tool_accuracy, precision, recall,
    trajectory_order, trajectory_efficiency, trajectory_data_flow.
    """
    tool_metrics = compute_tool_accuracy(expected_tools, actual_tools, strict_args)
    trajectory_order = compute_trajectory_order(expected_tools, actual_tools)
    trajectory_efficiency = compute_trajectory_efficiency(expected_tools, actual_tools)
    data_flow = compute_data_flow(actual_tools)

    return {
        **tool_metrics,
        "trajectory_order": round(trajectory_order, 4),
        "trajectory_efficiency": round(trajectory_efficiency, 4),
        "trajectory_data_flow": round(data_flow, 4),
    }
