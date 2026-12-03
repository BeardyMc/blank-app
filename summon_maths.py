import math
from pathlib import Path
import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parent
DATA_DIR = REPO_ROOT / "data"

RARITY_COLS = [
    "Common",
    "Rare",
    "Epic",
    "Legendary",
    "Ultimate",
    "Mythic",
    "Heroic",
    "Infinite",
    "Eternal",
]

SUMMARY_COLS = [
    "player_name",
    "Skill ticket points without ascending",
    "Skill ticket points if ascend",
    "Egg Points from mergers",
    "Ascend pet tier",
    "Mount summon points without ascending",
    "Mount merge points without ascending",
    "Ascending mounts points",
    "Mount mergers if ascending",
]

SKILL_POINTS_PER_SUMMON = 225.0
SKILL_SUMMONS_PER_BATCH = 5
MAX_SKILL_EFFICIENCY_COST = 140.0
SKILL_SAFE_TARGET_LVL = 36

EGG_SUMMON_COST = 100.0
EGG_POINTS_PER_MERGE = 2250.0
EGG_SKIP_ASCENSION_SUMMONS = 1935.0
MAX_EGG_EXTRA_CHANCE = 50.0
EGG_SAFE_TARGET_LVL = 38

MOUNT_BASE_COST = 50.0
MOUNT_POINTS_PER_UNIT = 1080.0
MOUNT_SKIP_TIER_MOUNTS = 1980.0
MOUNT_SKIP_TIER_MERGES = 1979.0
MAX_MOUNT_EXTRA_CHANCE = 50.0
MAX_MOUNT_COST_REDUCTION = 30.0
MOUNT_SAFE_TARGET_LVL = 48

HAMMER_POINTS_BY_FORGE_LVL: dict[int, float] = {
    1: 2.0,
    2: 2.0,
    3: 2.0,
    4: 2.0,
    5: 2.0,
    6: 2.0,
    7: 2.0,
    8: 2.004,
    9: 2.02,
    10: 2.04,
    11: 2.082,
    12: 2.17,
    13: 2.34,
    14: 2.682,
    15: 3.364,
    16: 3.57,
    17: 3.9985,
    18: 4.0005,
    19: 4.005,
    20: 4.0125,
    21: 4.0205,
    22: 4.045,
    23: 4.09,
    24: 4.181,
    25: 4.3625,
    26: 4.5645,
    27: 4.685,
    28: 4.79,
    29: 4.9306,
    30: 5.0,
    31: 5.0,
    32: 5.0,
    33: 5.0,
    34: 5.0,
    35: 5.0,
    36: 5.0,
    37: 5.0,
    38: 5.0,
    39: 5.0,
    40: 5.0,
    41: 5.0,
    42: 5.0,
    43: 5.0,
    44: 5.0,
    45: 5.0,
    46: 5.0,
    47: 5.0,
    48: 5.0,
    49: 5.0,
    50: 5.0,
}


def get_hammer_points_per_hammer(forge_lvl) -> float:
  """Returns points earned per hammer for a given forge level (clamped to 1..50)."""
  try:
    lvl = int(float(forge_lvl))
  except (TypeError, ValueError):
    lvl = 1
  lvl = max(1, min(50, lvl))
  return float(HAMMER_POINTS_BY_FORGE_LVL.get(lvl, 2.0))


def compute_hammer_pillar(players_df: pd.DataFrame) -> pd.DataFrame:
  """Computes total hammers, points per hammer, and total hammer points per player."""
  if players_df is None or players_df.empty:
    return pd.DataFrame(
        columns=[
            "player_name",
            "hammers",
            "forge_lvl",
            "pts_per_hammer",
            "hammer_points",
        ]
    )

  rows = []
  for _, row in players_df.iterrows():
    name = str(row.get("player_name") or "").strip()
    if not name:
      continue
    hammers = max(0, int(pd.to_numeric(row.get("hammers", 0), errors="coerce") or 0))
    forge_lvl = max(
        1,
        min(
            50,
            int(pd.to_numeric(row.get("forge_lvl", 1), errors="coerce") or 1),
        ),
    )
    pts_per_hammer = get_hammer_points_per_hammer(forge_lvl)
    hammer_points = hammers * pts_per_hammer

    rows.append({
        "player_name": name,
        "hammers": hammers,
        "forge_lvl": forge_lvl,
        "pts_per_hammer": pts_per_hammer,
        "hammer_points": hammer_points,
    })

  return pd.DataFrame(rows)



def _prep_summon_table(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, dict]]:
  """Normalizes summon CSV columns and returns (sorted_df, level_lookup_dict)."""
  clean = df.copy()
  clean["Level"] = clean["Level"].astype(str).str.strip()
  clean["Summon"] = (
      pd.to_numeric(clean["Summon"], errors="coerce").fillna(0).astype(int)
  )
  clean["Total required"] = (
      pd.to_numeric(clean["Total required"], errors="coerce")
      .fillna(0)
      .astype(int)
  )
  for col in RARITY_COLS:
    if col in clean.columns:
      clean[col] = pd.to_numeric(clean[col], errors="coerce").fillna(0.0)

  clean = clean.sort_values("Total required").reset_index(drop=True)
  by_level = clean.set_index("Level").to_dict(orient="index")
  return clean, by_level


@st.cache_data
def load_summon_tables(
    data_dir: Path = DATA_DIR,
) -> dict[str, tuple[pd.DataFrame, dict[str, dict]]]:
  base = Path(data_dir)
  files = {
      "skill": base / "skill_summons.csv",
      "egg": base / "egg_summons.csv",
      "mount": base / "mount_summons.csv",
  }
  return {
      pillar: _prep_summon_table(pd.read_csv(path))
      for pillar, path in files.items()
  }


def parse_current_summons(
    lvl_str: str, by_level: dict[str, dict]
) -> tuple[int, dict]:
  """Converts '{level}_{summon}_{ascension}' into cumulative summons done so far."""
  parts = str(lvl_str or "").strip().split("_")
  if len(parts) != 3:
    anchor_row = by_level.get("1_0_0", {"Summon": 0, "Total required": 0})
    return 0, anchor_row

  lvl, raw_summon, asc = parts[0].strip(), parts[1].strip(), parts[2].strip()
  try:
    summon_offset = int(raw_summon)
  except ValueError:
    summon_offset = 0

  anchor_key = f"{lvl}_0_{asc}"
  row = by_level.get(anchor_key)
  if row is None:
    anchor_row = by_level.get("1_0_0", {"Summon": 0, "Total required": 0})
    return 0, anchor_row

  step_cap = int(row["Summon"])
  base_total = int(row["Total required"])
  valid_offset = summon_offset if 0 <= summon_offset < step_cap else 0
  return base_total + valid_offset, row


def find_reached_row(target_summons: int, sorted_df: pd.DataFrame) -> pd.Series:
  """Finds the highest CSV row whose 'Total required' is <= target_summons."""
  reached = sorted_df[sorted_df["Total required"] <= max(0, int(target_summons))]
  if reached.empty:
    return sorted_df.iloc[0]
  return reached.iloc[-1]


def _resolve_capped_row(
    target_summons: float,
    asc_tier: int,
    sorted_df: pd.DataFrame,
    by_level: dict[str, dict],
) -> pd.Series:
  """Resolves the CSV row for `target_summons`, preferring `100_0_{asc_tier}` when at a tier cap."""
  cap_key = f"100_0_{asc_tier}"
  if cap_key in by_level and float(by_level[cap_key]["Total required"]) == float(
      target_summons
  ):
    row_dict = dict(by_level[cap_key])
    row_dict["Level"] = cap_key
    return pd.Series(row_dict)

  # Restrict search to rows belonging to `asc_tier` so boundary ties don't leak into `1_0_{asc_tier+1}`
  tier_df = sorted_df[
      sorted_df["Level"].str.endswith(f"_{asc_tier}")
  ].reset_index(drop=True)
  if not tier_df.empty:
    return find_reached_row(int(target_summons), tier_df)
  return find_reached_row(int(target_summons), sorted_df)


def format_display_level(level_str: str) -> str:
  """Formats '36_0_2' or '36_95_2' as '36 2⭐' without sub-step counts."""
  parts = str(level_str or "1_0_0").strip().split("_")
  if len(parts) >= 3:
    lvl = parts[0].strip()
    asc = parts[2].strip()
    return f"{lvl} {asc}⭐"
  return str(level_str or "").strip()


def _get_max_unlocked_rarity(row: pd.Series) -> tuple[str, float]:
  """Returns (highest_rarity_name, chance_pct) for non-zero rarity columns on a row."""
  active_name, active_val = "Common", float(row.get("Common", 0.0))
  for col in RARITY_COLS:
    if col in row.index and float(row[col]) > 0.0:
      active_name = col
      active_val = float(row[col])
  return active_name, active_val


def _parse_ascension(lvl_str: str) -> int:
  parts = str(lvl_str or "1_0_0").strip().split("_")
  if len(parts) == 3:
    try:
      return max(0, min(3, int(parts[2].strip())))
    except ValueError:
      return 0
  return 0


def _simulate_pillar_ascensions(
    cur_summons: int,
    cur_asc: int,
    added_summons: float,
    safe_target_lvl: int,
    by_level: dict[str, dict],
) -> tuple[bool, float, float, int, int]:
  """Simulates summoning with safe ascension gating into subsequent tiers.

  Ascending itself costs 0 summons (100_0_{a} and 1_0_{a+1} share Total required).
  A player only enters `next_asc` if remaining summons can reach
  `{safe_target_lvl}_0_{next_asc}` without dropping below safe power.
  If blocked from entering `next_asc`, they stop at `100_0_{active_asc}` and
  excess summons beyond that cap are excluded.

  Returns:
    ascended: True if player safely reached safe_target_lvl in at least cur_asc + 1
    effective_added_summons: summons counted (capped if blocked from next ascension)
    final_cumulative_summons: cumulative summons reached at the stopping point
    tiers_ascended: number of ascensions safely entered (0, 1, 2, or 3)
    final_asc_tier: ascension tier where simulation stopped
  """
  added = max(0.0, float(added_summons))
  cur_total = float(cur_summons)

  if cur_asc >= 3:
    return False, added, cur_total + added, 0, 3

  cap_cur_row = by_level.get(f"100_0_{cur_asc}")
  cap_cur_req = (
      float(cap_cur_row["Total required"]) if cap_cur_row else cur_total
  )
  to_cur_cap = max(0.0, cap_cur_req - cur_total)

  spent_in_cur = min(added, to_cur_cap)
  rem = max(0.0, added - spent_in_cur)
  spent = spent_in_cur
  final_total = cur_total + spent_in_cur
  active_asc = cur_asc
  tiers_ascended = 0

  for next_asc in range(cur_asc + 1, 4):
    start_row = by_level.get(f"1_0_{next_asc}")
    safe_row = by_level.get(f"{safe_target_lvl}_0_{next_asc}")
    if not start_row or not safe_row:
      break

    start_req = float(start_row["Total required"])
    safe_req = float(safe_row["Total required"])
    needed_for_safe = max(0.0, safe_req - start_req)

    # Cannot safely reach safe_target_lvl in next_asc -> stop at current tier cap (100_0_{active_asc})
    if rem < needed_for_safe:
      cap_active_row = by_level.get(f"100_0_{active_asc}")
      if cap_active_row:
        cap_active_req = float(cap_active_row["Total required"])
        final_total = cap_active_req
        spent = max(0.0, cap_active_req - cur_total)
      rem = 0.0
      break

    # Safe to enter next_asc
    active_asc = next_asc
    tiers_ascended += 1

    if next_asc < 3:
      cap_next_row = by_level.get(f"100_0_{next_asc}")
      cap_next_req = (
          float(cap_next_row["Total required"]) if cap_next_row else start_req
      )
      max_in_tier = max(0.0, cap_next_req - start_req)
      tier_spend = min(rem, max_in_tier)
      spent += tier_spend
      rem -= tier_spend
      final_total = start_req + tier_spend
    else:
      # Safely in A3 past safe_target_lvl -> spend all remaining summons
      spent += rem
      final_total = start_req + rem
      rem = 0.0

  return (tiers_ascended > 0), spent, final_total, tiers_ascended, active_asc


def _summon_mounts_in_batches(
    clockwinders: float, cost_reduction_pct: float
) -> int:
  """Spends clockwinders in 50-mount batches, then 15-mount batches, then singles."""
  rem_w = max(0, int(math.floor(clockwinders)))
  red_factor = max(0.0, 1.0 - cost_reduction_pct / 100.0)
  unit_cost = MOUNT_BASE_COST * red_factor

  if unit_cost <= 0:
    return 0

  summoned = 0

  cost_50 = max(1, int(round(50 * unit_cost)))
  batches_50 = rem_w // cost_50
  summoned += batches_50 * 50
  rem_w -= batches_50 * cost_50

  cost_15 = max(1, int(round(15 * unit_cost)))
  batches_15 = rem_w // cost_15
  summoned += batches_15 * 15
  rem_w -= batches_15 * cost_15

  cost_1 = max(1, int(round(unit_cost)))
  singles = rem_w // cost_1
  summoned += singles

  return summoned


def compute_skill_pillar(
    players_df: pd.DataFrame,
    skill_df: pd.DataFrame,
    skill_map: dict[str, dict],
) -> tuple[dict[str, dict[str, float]], pd.DataFrame]:
  """Computes per-player skill points and an ascension-eligible ranking table."""
  per_player_skill: dict[str, dict[str, float]] = {}
  candidates: list[dict] = []

  for _, player in players_df.iterrows():
    name = str(player.get("player_name") or "Unknown").strip()
    raw_lvl = str(player.get("skill_level") or "1_0_0").strip()
    cur_asc = _parse_ascension(raw_lvl)
    skill_cur, _ = parse_current_summons(raw_lvl, skill_map)

    cost = float(player.get("skill_summon_cost") or 0.0)
    tickets = float(player.get("skill_tickets") or 0.0)

    if cost > 0:
      summons_avail = SKILL_SUMMONS_PER_BATCH * int(tickets // cost)
      efficiency_pct = (MAX_SKILL_EFFICIENCY_COST / cost) * 100.0
    else:
      summons_avail = 0
      efficiency_pct = 0.0

    # Already starting in A3: no ascension gate, all summons are valid
    if cur_asc >= 3:
      pts = SKILL_POINTS_PER_SUMMON * summons_avail
      per_player_skill[name] = {"no_asc": pts, "if_asc": pts}
      continue

    cap_cur_row = skill_map.get(f"100_0_{cur_asc}")
    cap_cur_total = (
        int(cap_cur_row["Total required"]) if cap_cur_row else skill_cur
    )
    summons_to_cap = max(0, cap_cur_total - skill_cur)

    used_no_asc = min(summons_avail, summons_to_cap)
    pts_no_asc = SKILL_POINTS_PER_SUMMON * used_no_asc

    (
        can_ascend,
        total_used_if_asc,
        final_summon_total,
        _,
        final_asc_tier,
    ) = _simulate_pillar_ascensions(
        cur_summons=skill_cur,
        cur_asc=cur_asc,
        added_summons=float(summons_avail),
        safe_target_lvl=SKILL_SAFE_TARGET_LVL,
        by_level=skill_map,
    )

    if can_ascend:
      pts_if_asc = SKILL_POINTS_PER_SUMMON * total_used_if_asc
      reached_row = _resolve_capped_row(
          final_summon_total, final_asc_tier, skill_df, skill_map
      )
      max_tier_name, max_tier_pct = _get_max_unlocked_rarity(reached_row)

      candidates.append({
          "Player": name,
          "Skill Points (Ascend)": pts_if_asc,
          "Points Gain vs No Ascend": pts_if_asc - pts_no_asc,
          "Final Level": format_display_level(str(reached_row["Level"])),
          "Max Tier": max_tier_name,
          "Max Tier %": round(max_tier_pct, 2),
          "Efficiency %": round(efficiency_pct, 2),
          "Summon Cost": int(cost) if cost > 0 else 0,
      })
    else:
      pts_if_asc = 0.0

    per_player_skill[name] = {"no_asc": pts_no_asc, "if_asc": pts_if_asc}

  candidates_df = pd.DataFrame(candidates)
  if not candidates_df.empty:
    candidates_df = candidates_df.sort_values(
        by=["Efficiency %", "Skill Points (Ascend)"],
        ascending=[False, False],
    ).reset_index(drop=True)

  return per_player_skill, candidates_df


def compute_egg_pillar(
    players_df: pd.DataFrame,
    egg_df: pd.DataFrame,
    egg_map: dict[str, dict],
) -> tuple[dict[str, dict], pd.DataFrame]:
  """Computes per-player egg merger/ascension points and ascension candidates."""
  per_player_egg: dict[str, dict] = {}
  candidates: list[dict] = []

  for _, player in players_df.iterrows():
    name = str(player.get("player_name") or "Unknown").strip()
    raw_lvl = str(player.get("egg_summon_lvl") or "1_0_0").strip()
    cur_asc = _parse_ascension(raw_lvl)
    egg_cur, _ = parse_current_summons(raw_lvl, egg_map)

    mergers_avail = float(player.get("pets_to_merge") or 0.0)
    eggshells = float(player.get("Eggshells") or 0.0)
    extra_chance = max(
        0.0,
        min(
            MAX_EGG_EXTRA_CHANCE, float(player.get("egg_summon_chance") or 0.0)
        ),
    )

    pts_no_asc = EGG_POINTS_PER_MERGE * mergers_avail
    efficiency_pct = (
        (100.0 + extra_chance) / (100.0 + MAX_EGG_EXTRA_CHANCE)
    ) * 100.0

    base_eggs_from_shells = float(int(max(0.0, eggshells) // EGG_SUMMON_COST))
    expected_new_eggs = base_eggs_from_shells * (1.0 + extra_chance / 100.0)

    # Already starting in A3: no ascension gate
    if cur_asc >= 3:
      pts_a3 = EGG_POINTS_PER_MERGE * (mergers_avail + expected_new_eggs)
      per_player_egg[name] = {
          "no_asc": pts_no_asc,
          "if_asc": pts_a3,
          "tier": "—",
      }
      continue

    (
        can_ascend,
        effective_eggs,
        final_summon_total,
        tiers_ascended,
        final_asc_tier,
    ) = _simulate_pillar_ascensions(
        cur_summons=egg_cur,
        cur_asc=cur_asc,
        added_summons=expected_new_eggs,
        safe_target_lvl=EGG_SAFE_TARGET_LVL,
        by_level=egg_map,
    )

    if can_ascend:
      skipped_tiers = max(0, tiers_ascended - 1)
      total_mergers_if_asc = (
          mergers_avail
          + effective_eggs
          + (skipped_tiers * EGG_SKIP_ASCENSION_SUMMONS)
      )
      pts_if_asc = EGG_POINTS_PER_MERGE * total_mergers_if_asc

      reached_row = _resolve_capped_row(
          final_summon_total, final_asc_tier, egg_df, egg_map
      )
      tier_label = format_display_level(str(reached_row["Level"]))
      max_tier_name, max_tier_pct = _get_max_unlocked_rarity(reached_row)

      candidates.append({
          "Player": name,
          "Egg Points (Ascend)": pts_if_asc,
          "Expected Eggs from Shells": round(effective_eggs, 2),
          "Skipped Ascension": "Yes" if skipped_tiers > 0 else "No",
          "Ascend Pet Tier": tier_label,
          "Max Tier": max_tier_name,
          "Max Tier %": round(max_tier_pct, 2),
          "Efficiency %": round(efficiency_pct, 2),
          "Extra Chance %": int(extra_chance),
      })
    else:
      pts_if_asc = 0.0
      tier_label = "—"

    per_player_egg[name] = {
        "no_asc": pts_no_asc,
        "if_asc": pts_if_asc,
        "tier": tier_label,
    }

  candidates_df = pd.DataFrame(candidates)
  if not candidates_df.empty:
    candidates_df = candidates_df.sort_values(
        by=["Efficiency %", "Egg Points (Ascend)"],
        ascending=[False, False],
    ).reset_index(drop=True)

  return per_player_egg, candidates_df


def compute_mount_pillar(
    players_df: pd.DataFrame,
    mount_df: pd.DataFrame,
    mount_map: dict[str, dict],
) -> tuple[dict[str, dict], pd.DataFrame]:
  """Computes per-player mount summon/merge/ascend points and ascension candidates."""
  per_player_mount: dict[str, dict] = {}
  candidates: list[dict] = []

  max_eff_rate = (1.0 + MAX_MOUNT_EXTRA_CHANCE / 100.0) / (
      MOUNT_BASE_COST * (1.0 - MAX_MOUNT_COST_REDUCTION / 100.0)
  )

  for _, player in players_df.iterrows():
    name = str(player.get("player_name") or "Unknown").strip()
    raw_lvl = str(player.get("mount_summon_lvl") or "1_0_0").strip()
    cur_asc = _parse_ascension(raw_lvl)
    mount_cur, _ = parse_current_summons(raw_lvl, mount_map)

    clockwinders = float(player.get("mount_clockwinders") or 0.0)
    mount_mergers = float(player.get("mount_mergers") or 0.0)
    cost_red = max(
        0.0,
        min(
            MAX_MOUNT_COST_REDUCTION,
            float(player.get("mount_cost_reduction") or 0.0),
        ),
    )
    extra_chance = max(
        0.0,
        min(
            MAX_MOUNT_EXTRA_CHANCE,
            float(player.get("mount_extra_chance") or 0.0),
        ),
    )

    base_summoned = _summon_mounts_in_batches(clockwinders, cost_red)
    n_summoned = base_summoned * (1.0 + extra_chance / 100.0)

    cur_eff_rate = (1.0 + extra_chance / 100.0) / (
        MOUNT_BASE_COST * (1.0 - cost_red / 100.0)
    )
    efficiency_pct = (cur_eff_rate / max_eff_rate) * 100.0

    # Already starting in A3: no ascension gate, all summons are valid
    if cur_asc >= 3:
      summon_pts_a3 = MOUNT_POINTS_PER_UNIT * n_summoned
      total_mergeable_a3 = n_summoned + mount_mergers
      merge_pts_a3 = (
          MOUNT_POINTS_PER_UNIT * max(0.0, total_mergeable_a3 - 1.0)
          if total_mergeable_a3 > 0
          else 0.0
      )
      total_a3 = summon_pts_a3 + merge_pts_a3
      per_player_mount[name] = {
          "summon_no_asc": summon_pts_a3,
          "merge_no_asc": merge_pts_a3,
          "ascend_pts": total_a3,
          "mergers_if_asc": mount_mergers,
      }
      continue

    # Without ascending: capped at 100_0_{cur_asc}
    cap_cur_row = mount_map.get(f"100_0_{cur_asc}")
    cap_cur_req = (
        float(cap_cur_row["Total required"])
        if cap_cur_row
        else float(mount_cur)
    )
    summons_no_asc_capped = min(
        n_summoned, max(0.0, cap_cur_req - float(mount_cur))
    )

    summon_pts_no_asc = MOUNT_POINTS_PER_UNIT * summons_no_asc_capped
    total_mergeable_no_asc = summons_no_asc_capped + mount_mergers
    merge_pts_no_asc = (
        MOUNT_POINTS_PER_UNIT * max(0.0, total_mergeable_no_asc - 1.0)
        if total_mergeable_no_asc > 0
        else 0.0
    )
    base_no_asc_total = summon_pts_no_asc + merge_pts_no_asc

    (
        can_ascend,
        effective_summoned,
        final_summon_total,
        tiers_ascended,
        final_asc_tier,
    ) = _simulate_pillar_ascensions(
        cur_summons=mount_cur,
        cur_asc=cur_asc,
        added_summons=n_summoned,
        safe_target_lvl=MOUNT_SAFE_TARGET_LVL,
        by_level=mount_map,
    )

    if can_ascend:
      skipped_tiers = max(0, tiers_ascended - 1)
      lvl48_next_req = float(
          mount_map[f"{MOUNT_SAFE_TARGET_LVL}_0_{cur_asc + 1}"][
              "Total required"
          ]
      )
      summons_up_to_48 = max(0.0, lvl48_next_req - float(mount_cur))
      post_48_summons = max(0.0, final_summon_total - lvl48_next_req)

      if skipped_tiers > 0:
        ascend_pts = base_no_asc_total + MOUNT_POINTS_PER_UNIT * (
            skipped_tiers * (MOUNT_SKIP_TIER_MOUNTS + MOUNT_SKIP_TIER_MERGES)
            + post_48_summons
        )
        mergers_if_asc = mount_mergers + skipped_tiers * MOUNT_SKIP_TIER_MERGES
      else:
        ascend_pts = base_no_asc_total + MOUNT_POINTS_PER_UNIT * (
            summons_up_to_48 + post_48_summons
        )
        mergers_if_asc = mount_mergers

      reached_row = _resolve_capped_row(
          final_summon_total, final_asc_tier, mount_df, mount_map
      )
      max_tier_name, max_tier_pct = _get_max_unlocked_rarity(reached_row)

      candidates.append({
          "Player": name,
          "Ascending mounts points": round(ascend_pts, 1),
          "Expected Mounts Summoned": round(effective_summoned, 2),
          "Skipped Ascension": "Yes" if skipped_tiers > 0 else "No",
          "Final Level": format_display_level(str(reached_row["Level"])),
          "Max Tier": max_tier_name,
          "Max Tier %": round(max_tier_pct, 2),
          "Efficiency %": round(efficiency_pct, 2),
          "Cost Red %": int(cost_red),
          "Extra Chance %": int(extra_chance),
      })
    else:
      ascend_pts = 0.0
      mergers_if_asc = mount_mergers

    per_player_mount[name] = {
        "summon_no_asc": summon_pts_no_asc,
        "merge_no_asc": merge_pts_no_asc,
        "ascend_pts": ascend_pts,
        "mergers_if_asc": mergers_if_asc,
    }

  candidates_df = pd.DataFrame(candidates)
  if not candidates_df.empty:
    candidates_df = candidates_df.sort_values(
        by=["Efficiency %", "Ascending mounts points"],
        ascending=[False, False],
    ).reset_index(drop=True)

  return per_player_mount, candidates_df


def compute_player_summary(
    players_df: pd.DataFrame,
    summon_tables: dict[str, tuple[pd.DataFrame, dict[str, dict]]],
) -> pd.DataFrame:
  """Builds the per-player summary table sequentially across all players."""
  skill_df, skill_map = summon_tables["skill"]
  egg_df, egg_map = summon_tables["egg"]
  mount_df, mount_map = summon_tables["mount"]

  per_player_skill, _ = compute_skill_pillar(players_df, skill_df, skill_map)
  per_player_egg, _ = compute_egg_pillar(players_df, egg_df, egg_map)
  per_player_mount, _ = compute_mount_pillar(players_df, mount_df, mount_map)
  results = []

  for _, player in players_df.iterrows():
    name = str(player.get("player_name") or "Unknown").strip()
    skill_scores = per_player_skill.get(name, {"no_asc": 0.0, "if_asc": 0.0})
    egg_scores = per_player_egg.get(
        name, {"no_asc": 0.0, "if_asc": 0.0, "tier": "—"}
    )
    mount_scores = per_player_mount.get(
        name,
        {
            "summon_no_asc": 0.0,
            "merge_no_asc": 0.0,
            "ascend_pts": 0.0,
            "mergers_if_asc": 0.0,
        },
    )

    results.append({
        "player_name": name,
        "Skill ticket points without ascending": skill_scores["no_asc"],
        "Skill ticket points if ascend": skill_scores["if_asc"],
        "Egg Points from mergers": egg_scores["no_asc"],
        "Ascend pet tier": egg_scores["tier"],
        "Mount summon points without ascending": mount_scores["summon_no_asc"],
        "Mount merge points without ascending": mount_scores["merge_no_asc"],
        "Ascending mounts points": mount_scores["ascend_pts"],
        "Mount mergers if ascending": mount_scores["mergers_if_asc"],
    })

  if not results:
    return pd.DataFrame(columns=SUMMARY_COLS)
  return pd.DataFrame(results)[SUMMARY_COLS]
