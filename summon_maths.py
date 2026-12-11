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

def _parse_level_parts(lvl_str: str) -> tuple[int, int, int]:
  """Parses '{level}_{summon}_{ascension}' into (lvl, summon_offset, asc) ints."""
  parts = str(lvl_str or "1_0_0").strip().split("_")
  if len(parts) != 3:
    return 1, 0, 0
  try:
    lvl = int(parts[0].strip())
  except ValueError:
    lvl = 1
  try:
    sub = int(parts[1].strip())
  except ValueError:
    sub = 0
  try:
    asc = max(0, int(parts[2].strip()))
  except ValueError:
    asc = 0
  return lvl, sub, asc


def find_reached_row(target_summons: int, sorted_df: pd.DataFrame) -> pd.Series:
  """Finds the highest CSV row whose 'Total required' is <= target_summons."""
  reached = sorted_df[sorted_df["Total required"] <= max(0, int(target_summons))]
  if reached.empty:
    return sorted_df.iloc[0]
  return reached.iloc[-1]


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
      return max(0, int(parts[2].strip()))
    except ValueError:
      return 0
  return 0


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



SKILL_POINTS_PER_SUMMON = 225.0
SKILL_SUMMONS_PER_BATCH = 5
MAX_SKILL_EFFICIENCY_COST = 140.0
SKILL_SAFE_LEVEL = 36
SKILL_ASCENSION_CAP_LEVEL = 100


def _build_skill_tier_index(max_asc: int) -> dict[tuple[int, str], int]:
  """Maps (asc_star, rarity_name) -> sequential tier step (Heroic/Infinite/Eternal only at 3*)."""
  index: dict[tuple[int, str], int] = {}
  step = 0
  for asc in range(max_asc + 1):
    for rarity in RARITY_COLS:
      if asc < 3 and rarity in {"Heroic", "Infinite", "Eternal"}:
        continue
      index[(asc, rarity)] = step
      step += 1
  return index


def compute_skill_tiers_gained(
    start_asc: int,
    start_rarity: str,
    end_asc: int,
    end_rarity: str,
    max_asc: int = 3,
) -> int:
  """Returns number of skill tiers gained between start and end (asc_star, rarity) states."""
  tier_index = _build_skill_tier_index(max_asc)
  start_key = (max(0, int(start_asc)), str(start_rarity or "Common").strip())
  end_key = (max(0, int(end_asc)), str(end_rarity or "Common").strip())
  if start_key not in tier_index or end_key not in tier_index:
    return 0
  return max(0, tier_index[end_key] - tier_index[start_key])


def skill_point_simulator(
    players_df: pd.DataFrame,
    skill_df: pd.DataFrame | None = None,
    skill_map: dict[str, dict] | None = None,
) -> pd.DataFrame:
  """Simulates skill summons & multi-tier ascensions per player."""
  output_cols = [
      "Player",
      "max_points_without_ascending",
      "should_ascend",
      "points_from_ascending",
      "ascensions_gained",
      "leftover_skill_tickets",
      "tier_reached",
      "max_tier",
      "max_tier_pct",
      "efficiency_pct",
      "tier_increase",
  ]

  if players_df is None or players_df.empty:
    return pd.DataFrame(columns=output_cols)

  if skill_df is None or skill_map is None:
    skill_df, skill_map = load_skill_table()

  # Highest ascension defined in skill_summons.csv (currently 3, scales automatically if expanded)
  max_asc_in_csv = max(
      (_parse_ascension(lvl) for lvl in skill_map.keys()),
      default=3,
  )

  skill_tier_index = _build_skill_tier_index(max_asc_in_csv)
  
  results: list[dict] = []

  for _, player in players_df.iterrows():
    name = str(player.get("player_name") or "Unknown").strip()
    raw_lvl = str(player.get("skill_level") or "1_0_0").strip()
    cur_asc = _parse_ascension(raw_lvl)
    current_cum, _ = parse_current_summons(raw_lvl, skill_map)

    start_row = _resolve_capped_row(current_cum, cur_asc, skill_df, skill_map)
    start_rarity, _ = _get_max_unlocked_rarity(start_row)
    start_tier_idx = skill_tier_index.get((cur_asc, start_rarity), 0)


    leftover_resource = int(
        pd.to_numeric(player.get("skill_tickets", 0), errors="coerce") or 0
    )
    cost = int(
        pd.to_numeric(player.get("skill_summon_cost", 0), errors="coerce") or 0
    )

    if cost > 0:
      batches = leftover_resource // cost
      possible_summons = SKILL_SUMMONS_PER_BATCH * batches
      efficiency_pct = round((MAX_SKILL_EFFICIENCY_COST / float(cost)) * 100.0, 2)
    else:
      batches = 0
      possible_summons = 0
      efficiency_pct = 0.0

    # Already at max ascension in CSV: no further ascension gate exists
    if cur_asc >= max_asc_in_csv:
      points_without_ascending = SKILL_POINTS_PER_SUMMON * possible_summons
      should_ascend = False
      ascensions = 0
      points_from_ascending = 0.0
      leftover_resource -= batches * cost
      final_cum = current_cum + possible_summons

    else:
      simulate_summons = current_cum
      should_ascend = False
      ascensions = 0
      points = [0.0]
      active_asc = cur_asc

      # Step 1 batch (5 summons) at a time while tickets cover a summon batch
      while leftover_resource >= cost:
        next_asc = active_asc + 1
        cap_key = f"{SKILL_ASCENSION_CAP_LEVEL}_0_{active_asc}"
        safe_next_key = f"{SKILL_SAFE_LEVEL}_0_{next_asc}"

        cap_this_tier = (
            int(skill_map[cap_key]["Total required"])
            if cap_key in skill_map
            else None
        )

        # Check if we are already at the lvl 100 ascension gate of active_asc
        if cap_this_tier is not None and simulate_summons >= cap_this_tier:
          if next_asc > max_asc_in_csv or safe_next_key not in skill_map:
            break

          safe_next_cum = int(skill_map[safe_next_key]["Total required"])
          max_extra_summons = SKILL_SUMMONS_PER_BATCH * (
              leftover_resource // cost
          )

          # Gate check: can remaining tickets carry us to safe lvl 36 in next_asc?
          if (simulate_summons + max_extra_summons) < safe_next_cum:
            should_ascend = False
            break

          # Safe to ascend into next_asc
          should_ascend = True
          ascensions += 1
          active_asc = next_asc
          points.append(0.0)

        # Once in the top ascension at or past its safe level (e.g. 36_0_3),
        # spend all remaining full batches in one go and exit cleanly.
        top_safe_key = f"{SKILL_SAFE_LEVEL}_0_{max_asc_in_csv}"
        if (
            active_asc == max_asc_in_csv
            and top_safe_key in skill_map
            and simulate_summons >= int(skill_map[top_safe_key]["Total required"])
        ):
          full_batches = leftover_resource // cost
          extra_summons = SKILL_SUMMONS_PER_BATCH * full_batches
          simulate_summons += extra_summons
          points[ascensions] += SKILL_POINTS_PER_SUMMON * extra_summons
          leftover_resource %= cost
          break

        # Spend 1 batch (cost tickets -> 5 summons)
        leftover_resource -= cost
        if cap_this_tier is not None and active_asc < max_asc_in_csv:
          # Cap batch so it lands cleanly on 100_0_{active_asc} before testing the gate
          room_in_tier = max(0, cap_this_tier - simulate_summons)
          spent_summons = min(SKILL_SUMMONS_PER_BATCH, room_in_tier)
        else:
          spent_summons = SKILL_SUMMONS_PER_BATCH

        simulate_summons += spent_summons
        points[ascensions] += SKILL_POINTS_PER_SUMMON * spent_summons

      points_without_ascending = points[0]
      points_from_ascending = float(sum(points[1:]))
      final_cum = simulate_summons

    final_asc = cur_asc if cur_asc >= max_asc_in_csv else active_asc
    final_row = _resolve_capped_row(final_cum, final_asc, skill_df, skill_map)

    final_tier = format_display_level(str(final_row["Level"]))
    max_tier_name, max_tier_pct = _get_max_unlocked_rarity(final_row)
    should_ascend = ascensions > 0

    end_tier_idx = skill_tier_index.get(
        (final_asc, max_tier_name), start_tier_idx
    )
    tier_increase = max(0, end_tier_idx - start_tier_idx)

    results.append({
        "Player": name,
        "max_points_without_ascending": points_without_ascending,
        "should_ascend": should_ascend,
        "points_from_ascending": points_from_ascending,
        "ascensions_gained": ascensions,
        "leftover_skill_tickets": leftover_resource,
        "tier_reached": final_tier,
        "max_tier": max_tier_name,
        "max_tier_pct": round(max_tier_pct, 2),
        "efficiency_pct": efficiency_pct,
        "tier_increase": tier_increase,
    })

  return pd.DataFrame(results, columns=output_cols)



EGG_SUMMON_COST = 100
EGG_POINTS_PER_MERGE = 2250.0
EGG_SAFE_LEVEL = 38
EGG_ASCENSION_CAP_LEVEL = 100
MAX_EGG_EXTRA_CHANCE = 50.0

PET_DAMAGE_CSV = DATA_DIR / "pet_damage_by_level.csv"
PET_ASCENSION_MULT = 50.0
NUM_PETS = 3
PET_HEALTH_TO_DAMAGE_RATIO = 8.0

RARITY_RANK: dict[str, int] = {
    name: idx for idx, name in enumerate(RARITY_COLS)
}

@st.cache_data
def load_pet_damage_table(
    csv_path: Path = PET_DAMAGE_CSV,
) -> dict[int, dict[str, float]]:
  """Loads pet_damage_by_level.csv into {level: {rarity: base_damage}}."""
  df = pd.read_csv(csv_path)
  df["Level"] = pd.to_numeric(df["Level"], errors="coerce")
  df = df.dropna(subset=["Level"]).copy()
  df["Level"] = df["Level"].astype(int)

  table: dict[int, dict[str, float]] = {}
  for _, row in df.iterrows():
    lvl = int(row["Level"])
    lvl_map: dict[str, float] = {}
    for col in RARITY_COLS:
      if col in df.columns:
        lvl_map[col] = float(
            pd.to_numeric(row[col], errors="coerce") or 0.0
        )
    table[lvl] = lvl_map
  return table


def _pet_tier_rank(
    tier_name: str, asc_stars: int
) -> tuple[int, int]:
  """Ranks (asc_stars, rarity_idx) so higher stars outrank lower stars (e.g. Mythic 1* < Legendary 2*)."""
  rarity_idx = RARITY_RANK.get(str(tier_name or "").strip(), 0)
  return (max(0, int(asc_stars)), rarity_idx)



def _egg_tier_cap_total(
    active_asc: int,
    max_asc_in_csv: int,
    egg_map: dict[str, dict],
) -> int | None:
  """Returns 'Total required' for 100_0_{active_asc}, or 150_0_{active_asc} at top ascension."""
  cap_lvl = EGG_ASCENSION_CAP_LEVEL if active_asc < max_asc_in_csv else 150
  row = egg_map.get(f"{cap_lvl}_0_{active_asc}")
  if row is not None:
    return int(row["Total required"])
  fallback = egg_map.get(f"{EGG_ASCENSION_CAP_LEVEL}_0_{active_asc}")
  return int(fallback["Total required"]) if fallback is not None else None


RAW_POWER_UNITS: list[tuple[float, str]] = [
    (1e15, "q"),
    (1e12, "t"),
    (1e9, "b"),
    (1e6, "m"),
    (1e3, "k"),
]


def format_raw_power_3sf(value: float) -> str:
  """Formats raw power values (in full numeric units) to 3 sig figs with k/m/b/t/q."""
  try:
    num = float(value)
  except (TypeError, ValueError):
    return "0"
  if math.isnan(num) or math.isinf(num) or num == 0.0:
    return "0"

  sign = "-" if num < 0 else ""
  abs_val = abs(num)

  for threshold, suffix in RAW_POWER_UNITS:
    if abs_val >= threshold:
      scaled = abs_val / threshold
      sf_scaled = round(scaled, 3 - 1 - math.floor(math.log10(scaled)))
      if sf_scaled >= 1000.0:
        idx = RAW_POWER_UNITS.index((threshold, suffix))
        if idx > 0:
          threshold, suffix = RAW_POWER_UNITS[idx - 1]
          sf_scaled = round(
              abs_val / threshold,
              3 - 1 - math.floor(math.log10(abs_val / threshold)),
          )
      return f"{sign}{sf_scaled:.3g}{suffix}"

  return f"{sign}{abs_val:.3g}"


def compute_pet_power_gains(
    player: pd.Series | dict,
    ascensions_gained: int,
    target_tier: str,
    target_asc: int,
    pet_damage_table: dict[int, dict[str, float]],
) -> tuple[str, float, float]:
  """Returns (formatted_raw_gain, power_gain_pct, raw_gain_numeric) for the player's 3 pets."""
  user_pwr = float(
      pd.to_numeric(player.get("power_val", 0.0), errors="coerce") or 0.0
  )
  asc_gained = max(0, int(ascensions_gained))
  if user_pwr <= 0.0 or not pet_damage_table or asc_gained <= 0:
    return "0", 0.0, 0.0

  sample_pet_tier = str(player.get("pet_tier") or "Common").strip()
  sample_pet_asc = _parse_ascension(
      str(player.get("egg_summon_lvl") or "1_0_0")
  )

  if _pet_tier_rank(target_tier, target_asc) <= _pet_tier_rank(
      sample_pet_tier, sample_pet_asc
  ):
    return "0", 0.0, 0.0

  sample_pet_lvl = max(
      1,
      min(
          100,
          int(pd.to_numeric(player.get("pet_lvl", 1), errors="coerce") or 1),
      ),
  )
  raw_dmg = float(
      pd.to_numeric(player.get("pet_dmg", 0.0), errors="coerce") or 0.0
  )
  raw_hp = float(
      pd.to_numeric(player.get("pet_health", 0.0), errors="coerce") or 0.0
  )
  sample_pet_skew = str(player.get("pet_skew") or "Balanced").strip()

  sample_pet_pwr = 24.0 * raw_dmg + 3.0 * raw_hp

  norm_dmg = raw_dmg
  norm_hp = raw_hp
  if sample_pet_skew == "Damage":
    norm_dmg = raw_dmg / 1.5
    norm_hp = raw_hp * 2.0
  elif sample_pet_skew == "Health":
    norm_dmg = raw_dmg * 2.0
    norm_hp = raw_hp / 1.5

  lvl_row = pet_damage_table.get(sample_pet_lvl)
  lvl1_row = pet_damage_table.get(1)
  if not lvl_row or not lvl1_row:
    return "0", 0.0, 0.0

  lookup_ref_damage = float(lvl_row.get(sample_pet_tier, 0.0))
  lookup_ref_health = lookup_ref_damage * PET_HEALTH_TO_DAMAGE_RATIO
  if lookup_ref_damage <= 0.0 or lookup_ref_health <= 0.0:
    return "0", 0.0, 0.0

  user_dmg_multi = norm_dmg / lookup_ref_damage
  user_hp_multi = norm_hp / lookup_ref_health

  max_dmg_ref = float(lvl1_row.get(target_tier, 0.0))
  if max_dmg_ref <= 0.0:
    return "0", 0.0, 0.0
  max_hp_ref = max_dmg_ref * PET_HEALTH_TO_DAMAGE_RATIO

  asc_mult = PET_ASCENSION_MULT**asc_gained
  max_dmg_real = max_dmg_ref * user_dmg_multi * asc_mult
  max_hp_real = max_hp_ref * user_hp_multi * asc_mult
  max_new_pet_pwr = 24.0 * max_dmg_real + 3.0 * max_hp_real

  raw_gain = NUM_PETS * max_new_pet_pwr - NUM_PETS * sample_pet_pwr
  pct_gain = round(100.0 * raw_gain / user_pwr, 2)
  return format_raw_power_3sf(raw_gain), pct_gain, raw_gain


def egg_point_simulator(
    players_df: pd.DataFrame,
    egg_df: pd.DataFrame,
    egg_map: dict[str, dict],
) -> pd.DataFrame:
  """Simulates egg summons, mergers, and multi-tier ascensions per player."""
  output_cols = [
      "Player",
      "max_points_without_ascending",
      "should_ascend",
      "points_from_ascending",
      "ascensions_gained",
      "leftover_eggshells",
      "tier_reached",
      "max_tier",
      "max_tier_pct",
      "efficiency_pct",
      "raw_power_gain",
      "power_increase_pct", 
  ]

  if players_df is None or players_df.empty:
    return pd.DataFrame(columns=output_cols)

  max_asc_in_csv = max(
      (_parse_ascension(lvl) for lvl in egg_map.keys()),
      default=3,
  )

  pet_damage_table = load_pet_damage_table()

  results: list[dict] = []

  for _, player in players_df.iterrows():
    name = str(player.get("player_name") or "Unknown").strip()
    raw_lvl = str(player.get("egg_summon_lvl") or "1_0_0").strip()
    _, _, cur_asc = _parse_level_parts(raw_lvl)
    current_cum, _ = parse_current_summons(raw_lvl, egg_map)

    current_mergers = max(
        0,
        int(pd.to_numeric(player.get("pets_to_merge", 0), errors="coerce") or 0),
    )
    leftover_resource = max(
        0,
        int(pd.to_numeric(player.get("Eggshells", 0), errors="coerce") or 0),
    )
    raw_extra = float(
        pd.to_numeric(player.get("egg_summon_chance", 0), errors="coerce") or 0.0
    )
    extra_chance_pct = max(0.0, min(MAX_EGG_EXTRA_CHANCE, raw_extra))
    extra_chance_mult = 1.0 + (extra_chance_pct / 100.0)

    efficiency_pct = round(
        ((100.0 + extra_chance_pct) / (100.0 + MAX_EGG_EXTRA_CHANCE)) * 100.0,
        2,
    )

    if cur_asc >= max_asc_in_csv:
      batches_spent = leftover_resource // EGG_SUMMON_COST
      possible_summons = math.floor(extra_chance_mult * batches_spent)
      points_without_ascending = current_mergers * EGG_POINTS_PER_MERGE
      should_ascend = False
      ascensions = 0
      points_from_ascending = 0.0
      leftover_resource = leftover_resource - (batches_spent * EGG_SUMMON_COST)
      final_cum = current_cum + possible_summons

    else:
      simulate_summons = current_cum
      should_ascend = False
      ascensions = 0
      points: list[float] = [current_mergers * EGG_POINTS_PER_MERGE]
      active_asc = cur_asc

      while leftover_resource >= EGG_SUMMON_COST:
        cap_this_tier = _egg_tier_cap_total(
            active_asc, max_asc_in_csv, egg_map
        )
        if cap_this_tier is None:
          break

        summons_to_cap = max(0, cap_this_tier - simulate_summons)
        batches_needed = (
            0
            if summons_to_cap == 0
            else math.ceil(summons_to_cap / extra_chance_mult)
        )
        available_batches = leftover_resource // EGG_SUMMON_COST

        if available_batches >= batches_needed:
          eggs_gained = math.floor(batches_needed * extra_chance_mult)
          current_mergers += eggs_gained
          # Clamp at tier cap so bonus eggs don't spill into next ascension
          simulate_summons = cap_this_tier
          leftover_resource -= batches_needed * EGG_SUMMON_COST

          if active_asc >= max_asc_in_csv:
            break

          next_asc = active_asc + 1
          safe_next_row = egg_map.get(f"{EGG_SAFE_LEVEL}_0_{next_asc}")
          if safe_next_row is None:
            break

          safe_next_cum = int(safe_next_row["Total required"])
          rem_batches = leftover_resource // EGG_SUMMON_COST
          max_extra_summons = math.floor(extra_chance_mult * rem_batches)

          if (simulate_summons + max_extra_summons) < safe_next_cum:
            break

          ascensions += 1
          merge_pts = max(0, current_mergers - 1) * EGG_POINTS_PER_MERGE
          points.append(merge_pts)
          current_mergers = 0
          active_asc = next_asc

        else:
          eggs_gained = math.floor(extra_chance_mult * available_batches)
          current_mergers += eggs_gained
          simulate_summons += eggs_gained
          leftover_resource %= EGG_SUMMON_COST
          break

      points_without_ascending = points[0]
      points_from_ascending = float(sum(points[1:]))
      final_cum = simulate_summons
      should_ascend = ascensions > 0

    final_asc = cur_asc if cur_asc >= max_asc_in_csv else active_asc
    final_row = _resolve_capped_row(final_cum, final_asc, egg_df, egg_map)

    final_tier = format_display_level(str(final_row["Level"]))
    max_tier_name, max_tier_pct = _get_max_unlocked_rarity(final_row)

    raw_power_gain_str, power_increase_pct, _ = compute_pet_power_gains(
        player=player,
        ascensions_gained=ascensions,
        target_tier=max_tier_name,
        target_asc=final_asc,
        pet_damage_table=pet_damage_table,
    )

    results.append({
        "Player": name,
        "max_points_without_ascending": points_without_ascending,
        "should_ascend": should_ascend,
        "points_from_ascending": points_from_ascending,
        "ascensions_gained": ascensions,
        "leftover_eggshells": leftover_resource,
        "tier_reached": final_tier,
        "max_tier": max_tier_name,
        "max_tier_pct": round(max_tier_pct, 2),
        "efficiency_pct": efficiency_pct,
        "raw_power_gain": raw_power_gain_str,
        "power_increase_pct": power_increase_pct,
    })

  return pd.DataFrame(results, columns=output_cols)



BASE_CLOCKWINDER_COST = 50
MAX_MOUNT_EXTRA_CHANCE = 50
MOUNT_POINTS_PER_UNIT = 1080.0
MOUNT_SAFE_LEVEL = 31
MOUNT_ASCENSION_CAP_LEVEL = 100
MAX_MOUNT_COST_REDUCTION = 30


MOUNT_DAMAGE_CSV = DATA_DIR / "mount_damage_by_level.csv"
MOUNT_ASCENSION_MULT = 50.0
NUM_MOUNTS = 1
MOUNT_HEALTH_TO_DAMAGE_RATIO = 8.0


@st.cache_data
def load_mount_damage_table(
    csv_path: Path = MOUNT_DAMAGE_CSV,
) -> dict[int, dict[str, float]]:
  """Loads mount_damage_by_level.csv into {level: {rarity: base_damage}}."""
  df = pd.read_csv(csv_path)
  df.columns = df.columns.astype(str).str.strip()
  df["Level"] = pd.to_numeric(df["Level"], errors="coerce")
  df = df.dropna(subset=["Level"]).copy()
  df["Level"] = df["Level"].astype(int)

  table: dict[int, dict[str, float]] = {}
  for _, row in df.iterrows():
    lvl = int(row["Level"])
    lvl_map: dict[str, float] = {}
    for col in RARITY_COLS:
      if col in df.columns:
        lvl_map[col] = float(
            pd.to_numeric(row[col], errors="coerce") or 0.0
        )
    table[lvl] = lvl_map
  return table


def compute_mount_power_gains(
    player: pd.Series | dict,
    ascensions_gained: int,
    target_tier: str,
    target_asc: int,
    mount_damage_table: dict[int, dict[str, float]],
) -> tuple[str, float, float]:
  """Returns (formatted_raw_gain, power_gain_pct, raw_gain_numeric) for the player's mount."""
  user_pwr = float(
      pd.to_numeric(player.get("power_val", 0.0), errors="coerce") or 0.0
  )
  asc_gained = max(0, int(ascensions_gained))
  if user_pwr <= 0.0 or not mount_damage_table or asc_gained <= 0:
    return "0", 0.0, 0.0

  sample_mount_tier = str(player.get("mount_tier") or "Common").strip()
  sample_mount_asc = _parse_ascension(
      str(player.get("mount_summon_lvl") or "1_0_0")
  )

  if _pet_tier_rank(target_tier, target_asc) <= _pet_tier_rank(
      sample_mount_tier, sample_mount_asc
  ):
    return "0", 0.0, 0.0

  sample_mount_lvl = max(
      1,
      min(
          100,
          int(pd.to_numeric(player.get("mount_lvl", 1), errors="coerce") or 1),
      ),
  )
  raw_dmg = float(
      pd.to_numeric(player.get("mount_dmg", 0.0), errors="coerce") or 0.0
  )
  raw_hp = float(
      pd.to_numeric(player.get("mount_health", 0.0), errors="coerce") or 0.0
  )

  sample_mount_pwr = 24.0 * raw_dmg + 3.0 * raw_hp

  lvl_row = mount_damage_table.get(sample_mount_lvl)
  lvl1_row = mount_damage_table.get(1)
  if not lvl_row or not lvl1_row:
    return "0", 0.0, 0.0

  lookup_ref_damage = float(lvl_row.get(sample_mount_tier, 0.0))
  lookup_ref_health = lookup_ref_damage * MOUNT_HEALTH_TO_DAMAGE_RATIO
  if lookup_ref_damage <= 0.0 or lookup_ref_health <= 0.0:
    return "0", 0.0, 0.0

  user_dmg_multi = raw_dmg / lookup_ref_damage
  user_hp_multi = raw_hp / lookup_ref_health

  max_dmg_ref = float(lvl1_row.get(target_tier, 0.0))
  if max_dmg_ref <= 0.0:
    return "0", 0.0, 0.0
  max_hp_ref = max_dmg_ref * MOUNT_HEALTH_TO_DAMAGE_RATIO

  asc_mult = MOUNT_ASCENSION_MULT**asc_gained
  max_dmg_real = max_dmg_ref * user_dmg_multi * asc_mult
  max_hp_real = max_hp_ref * user_hp_multi * asc_mult
  max_new_mount_pwr = 24.0 * max_dmg_real + 3.0 * max_hp_real

  raw_gain = NUM_MOUNTS * max_new_mount_pwr - NUM_MOUNTS * sample_mount_pwr
  pct_gain = round(100.0 * raw_gain / user_pwr, 2)
  return format_raw_power_3sf(raw_gain), pct_gain, raw_gain


def _mount_tier_cap_total(
    active_asc: int,
    max_asc_in_csv: int,
    mount_map: dict[str, dict],
) -> int | None:
  """Returns 'Total required' for 100_0_{active_asc}, or 150_0_{active_asc} at top ascension."""
  cap_lvl = MOUNT_ASCENSION_CAP_LEVEL if active_asc < max_asc_in_csv else 150
  row = mount_map.get(f"{cap_lvl}_0_{active_asc}")
  if row is not None:
    return int(row["Total required"])
  fallback = mount_map.get(f"{MOUNT_ASCENSION_CAP_LEVEL}_0_{active_asc}")
  return int(fallback["Total required"]) if fallback is not None else None


def _mount_batch_cost(batches: int, cost_red_pct: float) -> int:
  """Returns clockwinder cost for `batches` (e.g. 1, 15, or 50), rounding up."""
  if batches <= 0:
    return 0
  raw_cost = batches * BASE_CLOCKWINDER_COST * (1.0 - (cost_red_pct / 100.0))
  return max(1, math.ceil(raw_cost - 1e-12))


def _clockwinders_to_mounts(
    clockwinders: int,
    extra_chance_mult: float,
    cost_red_pct: float,
) -> tuple[int, int]:
  """Converts clockwinders into estimated mounts gained and remaining clockwinders."""
  rem = max(0, int(clockwinders))
  summons = 0

  for batch_size in (50, 15, 1):
    batch_cost = _mount_batch_cost(batch_size, cost_red_pct)
    if batch_cost > 0:
      count = rem // batch_cost
      summons += count * batch_size
      rem %= batch_cost

  est_summons = math.floor(summons * extra_chance_mult + 1e-12)
  return est_summons, rem


def _summons_to_clockwinders(
    summons: int,
    extra_chance_mult: float,
    cost_red_pct: float,
) -> int:
  """Calculates clockwinders required to reach a target summon count using 50/15/1 batches."""
  target = max(0, int(summons))
  if target == 0:
    return 0

  mult = max(1.0, float(extra_chance_mult))
  clockwinders = 0

  max_batch = 50.0 * mult
  max_cost = _mount_batch_cost(50, cost_red_pct)
  mid_batch = 15.0 * mult
  mid_cost = _mount_batch_cost(15, cost_red_pct)
  min_batch = mult
  min_cost = _mount_batch_cost(1, cost_red_pct)

  max_count = math.floor((target / max_batch) + 1e-12)
  clockwinders += max_count * max_cost
  target = max(0.0, target - (max_count * max_batch))

  mid_count = math.floor((target / mid_batch) + 1e-12)
  clockwinders += mid_count * mid_cost
  target = max(0.0, target - (mid_count * mid_batch))

  if target > 1e-12:
    min_count = math.ceil((target / min_batch) - 1e-12)
    clockwinders += min_count * min_cost

  return int(clockwinders)


def mount_point_simulator(
    players_df: pd.DataFrame,
    mount_df: pd.DataFrame,
    mount_map: dict[str, dict],
) -> pd.DataFrame:
  """Simulates mount clockwinder summons, mergers, and multi-tier ascensions per player."""
  output_cols = [
      "Player",
      "max_summon_points_without_ascending",
      "max_merge_points_without_ascending",
      "should_ascend",
      "summon_points_from_ascending",
      "merge_points_from_ascending",
      "ascensions_gained",
      "leftover_mount_clockwinders",
      "tier_reached",
      "max_tier",
      "max_tier_pct",
      "efficiency_pct", 
      "raw_power_gain",
      "power_increase_pct",
  ]

  if players_df is None or players_df.empty:
    return pd.DataFrame(columns=output_cols)

  max_asc_in_csv = max(
      (_parse_ascension(lvl) for lvl in mount_map.keys()),
      default=3,
  )

  results: list[dict] = []

  max_eff_rate = (1.0 + MAX_MOUNT_EXTRA_CHANCE / 100.0) / (
      BASE_CLOCKWINDER_COST * (1.0 - MAX_MOUNT_COST_REDUCTION / 100.0)
  )

  mount_damage_table = load_mount_damage_table()

  for _, player in players_df.iterrows():
    name = str(player.get("player_name") or "Unknown").strip()
    raw_lvl = str(player.get("mount_summon_lvl") or "1_0_0").strip()
    current_cum, _ = parse_current_summons(raw_lvl, mount_map)
    _, _, cur_asc = _parse_level_parts(raw_lvl)

    current_mergers = max(
        0,
        int(
            pd.to_numeric(player.get("mount_mergers", 0), errors="coerce") or 0
        ),
    )
    leftover_resource = max(
        0,
        int(
            pd.to_numeric(player.get("mount_clockwinders", 0), errors="coerce")
            or 0
        ),
    )
    cost_red_pct = max(
        0.0,
        float(
            pd.to_numeric(player.get("mount_cost_reduction", 0), errors="coerce")
            or 0.0
        ),
    )
    extra_chance_pct = max(
        0.0,
        float(
            pd.to_numeric(player.get("mount_extra_chance", 0), errors="coerce")
            or 0.0
        ),
    )
    extra_chance_mult = 1.0 + (extra_chance_pct / 100.0)
    min_cost = _mount_batch_cost(1, cost_red_pct)

    
    cur_eff_rate = extra_chance_mult / (BASE_CLOCKWINDER_COST * (1.0 - cost_red_pct / 100.0)) 
    efficiency_pct = (cur_eff_rate / max_eff_rate) * 100.0 

    if cur_asc >= max_asc_in_csv:
      mounts_gained, leftover_resource = _clockwinders_to_mounts(
          leftover_resource, extra_chance_mult, cost_red_pct
      )
      summon_points_without_ascending = mounts_gained * MOUNT_POINTS_PER_UNIT
      merge_points_without_ascending = (
          mounts_gained + current_mergers
      ) * MOUNT_POINTS_PER_UNIT
      should_ascend = False
      ascensions = 0
      summon_points_from_ascending = 0.0
      merge_points_from_ascending = 0.0
      final_cum = current_cum + mounts_gained

    else:
      simulate_summons = current_cum
      ascensions = 0
      summon_points: list[float] = [0.0]
      merge_points: list[float] = [current_mergers * MOUNT_POINTS_PER_UNIT]
      active_asc = cur_asc

      while leftover_resource >= min_cost:
        cap_this_tier = _mount_tier_cap_total(
            active_asc, max_asc_in_csv, mount_map
        )
        if cap_this_tier is None:
          break

        summons_to_cap = max(0, cap_this_tier - simulate_summons)
        possible_mounts_summoned, pos_leftover_resource = (
            _clockwinders_to_mounts(
                leftover_resource, extra_chance_mult, cost_red_pct
            )
        )

        if possible_mounts_summoned >= summons_to_cap:
          mounts_gained = summons_to_cap
          current_mergers += mounts_gained
          # Clamp at tier cap so extra mounts don't spill into next ascension
          simulate_summons = cap_this_tier
          leftover_resource = max(
              0,
              leftover_resource
              - _summons_to_clockwinders(
                  mounts_gained, extra_chance_mult, cost_red_pct
              ),
          )

          summon_points[ascensions] += mounts_gained * MOUNT_POINTS_PER_UNIT
          merge_points[ascensions] = current_mergers * MOUNT_POINTS_PER_UNIT

          if active_asc >= max_asc_in_csv:
            break

          next_asc = active_asc + 1
          safe_next_row = mount_map.get(f"{MOUNT_SAFE_LEVEL}_0_{next_asc}")
          if safe_next_row is None:
            break

          safe_next_cum = int(safe_next_row["Total required"])
          rem_mount_summons, _ = _clockwinders_to_mounts(
              leftover_resource, extra_chance_mult, cost_red_pct
          )

          if (simulate_summons + rem_mount_summons) < safe_next_cum:
            break

          ascensions += 1
          current_mergers = 0
          merge_points.append(0.0)
          summon_points.append(0.0)
          active_asc = next_asc

        else:
          mounts_gained = possible_mounts_summoned
          leftover_resource = pos_leftover_resource
          current_mergers += mounts_gained
          simulate_summons += mounts_gained
          summon_points[ascensions] += mounts_gained * MOUNT_POINTS_PER_UNIT
          merge_points[ascensions] = current_mergers * MOUNT_POINTS_PER_UNIT
          break

      summon_points_without_ascending = summon_points[0]
      merge_points_without_ascending = merge_points[0]
      summon_points_from_ascending = float(sum(summon_points[1:]))
      merge_points_from_ascending = float(sum(merge_points[1:]))
      final_cum = simulate_summons
      should_ascend = ascensions > 0

    final_asc = cur_asc if cur_asc >= max_asc_in_csv else active_asc
    final_row = _resolve_capped_row(final_cum, final_asc, mount_df, mount_map)

    final_tier = format_display_level(str(final_row["Level"]))
    max_tier_name, max_tier_pct = _get_max_unlocked_rarity(final_row)

    raw_power_gain_str, power_increase_pct, _ = compute_mount_power_gains(
        player=player,
        ascensions_gained=ascensions,
        target_tier=max_tier_name,
        target_asc=final_asc,
        mount_damage_table=mount_damage_table,
    )


    results.append({
        "Player": name,
        "max_summon_points_without_ascending": summon_points_without_ascending,
        "max_merge_points_without_ascending": merge_points_without_ascending,
        "should_ascend": should_ascend,
        "summon_points_from_ascending": summon_points_from_ascending,
        "merge_points_from_ascending": merge_points_from_ascending,
        "ascensions_gained": ascensions,
        "leftover_mount_clockwinders": leftover_resource,
        "tier_reached": final_tier,
        "max_tier": max_tier_name,
        "max_tier_pct": round(max_tier_pct, 2),
        "efficiency_pct": efficiency_pct,
        "raw_power_gain": raw_power_gain_str, 
        "power_increase_pct": power_increase_pct,
    })

  return pd.DataFrame(results, columns=output_cols)



 
