import streamlit as st
from pvp_utils import load_player_resources
from summon_maths import (
    compute_hammer_pillar,
    egg_point_simulator,
    load_summon_tables,
    mount_point_simulator,
    skill_point_simulator,
)

if not st.session_state.get("arrival"):
  st.switch_page("streamlit_app.py")
  st.stop()

st.title("War Points Summary")

summon_tables = load_summon_tables()
players_df = st.session_state.get("players_resources_df")
if players_df is None:
  players_df = load_player_resources()
  st.session_state.players_resources_df = players_df

if players_df is None or players_df.empty:
  st.info("No player resource data available yet.")
  st.stop()

skill_df, skill_map = summon_tables["skill"]
egg_df, egg_map = summon_tables["egg"]
mount_df, mount_map = summon_tables["mount"]

# 1. Build base DataFrames
hammer_df = compute_hammer_pillar(players_df)
skill_sim_df = skill_point_simulator(players_df, skill_df, skill_map)
egg_sim_df = egg_point_simulator(players_df, egg_df, egg_map)
mount_sim_df = mount_point_simulator(players_df, mount_df, mount_map)

# 2. Sort general summary DataFrames
if not hammer_df.empty:
  hammer_df = hammer_df.sort_values(
      by="hammer_points", ascending=False
  ).reset_index(drop=True)

if not skill_sim_df.empty:
  skill_sim_df = skill_sim_df.sort_values(
      by=["max_points_without_ascending", "points_from_ascending"],
      ascending=[False, False],
  ).reset_index(drop=True)

if not egg_sim_df.empty:
  egg_sim_df = egg_sim_df.sort_values(
      by=["max_points_without_ascending", "points_from_ascending"],
      ascending=[False, False],
  ).reset_index(drop=True)

if not mount_sim_df.empty:
  mount_sim_df = mount_sim_df.sort_values(
      by=[
          "max_summon_points_without_ascending",
          "max_merge_points_without_ascending",
      ],
      ascending=[False, False],
  ).reset_index(drop=True)

# 3. Create & sort ascending DataFrames
skill_ascend_df = (
    skill_sim_df[skill_sim_df["should_ascend"] == True]
    .sort_values(
        by=["tier_increase", "points_from_ascending"],
        ascending=[False, False],
    )
    .reset_index(drop=True)
)

egg_ascend_df = (
    egg_sim_df[egg_sim_df["should_ascend"] == True]
    .sort_values(
        by=["power_increase_pct", "points_from_ascending"],
        ascending=[False, False],
    )
    .reset_index(drop=True)
)

mount_ascend_df = (
    mount_sim_df[mount_sim_df["should_ascend"] == True]
    .sort_values(
        by=[
            "power_increase_pct",
            "summon_points_from_ascending",
            "merge_points_from_ascending",
        ],
        ascending=[False, False, False],
    )
    .reset_index(drop=True)
)

# 4. Totals
total_hammers = int(hammer_df["hammers"].sum()) if not hammer_df.empty else 0
total_hammer_points = (
    int(hammer_df["hammer_points"].sum()) if not hammer_df.empty else 0
)

total_skill_no_asc = (
    float(skill_sim_df["max_points_without_ascending"].sum())
    if not skill_sim_df.empty
    else 0.0
)
total_skill_from_asc = (
    float(skill_sim_df["points_from_ascending"].sum())
    if not skill_sim_df.empty
    else 0.0
)

total_egg_no_asc = (
    float(egg_sim_df["max_points_without_ascending"].sum())
    if not egg_sim_df.empty
    else 0.0
)
total_egg_from_asc = (
    float(egg_sim_df["points_from_ascending"].sum())
    if not egg_sim_df.empty
    else 0.0
)
total_egg_ascend_players = len(egg_ascend_df)

total_mount_summon_no_asc = (
    float(mount_sim_df["max_summon_points_without_ascending"].sum())
    if not mount_sim_df.empty
    else 0.0
)
total_mount_merge_no_asc = (
    float(mount_sim_df["max_merge_points_without_ascending"].sum())
    if not mount_sim_df.empty
    else 0.0
)
total_mount_summon_from_asc = (
    float(mount_sim_df["summon_points_from_ascending"].sum())
    if not mount_sim_df.empty
    else 0.0
)
total_mount_merge_from_asc = (
    float(mount_sim_df["merge_points_from_ascending"].sum())
    if not mount_sim_df.empty
    else 0.0
)
total_mount_ascend_players = len(mount_ascend_df)

# 5. Column configs (renames + number/percentage formatting)
HAMMER_CONFIG = {
    "player_name": st.column_config.TextColumn("Player"),
    "hammers": st.column_config.NumberColumn("Hammers", format="%,.0f"),
    "hammer_points": st.column_config.NumberColumn(
        "Hammer Points", format="%,.0f"
    ),
}

SKILL_CONFIG = {
    "Player": st.column_config.TextColumn("Player"),
    "max_points_without_ascending": st.column_config.NumberColumn(
        "Pts (No Ascend)", format="%,.0f"
    ),
    "points_from_ascending": st.column_config.NumberColumn(
        "Pts From Ascend", format="%,.0f"
    ),
    "ascensions_gained": st.column_config.NumberColumn(
        "Ascensions", format="%,.0f"
    ),
    "leftover_skill_tickets": st.column_config.NumberColumn(
        "Leftover Tickets", format="%,.0f"
    ),
    "tier_reached": st.column_config.TextColumn("Lvl Reached"),
    "max_tier": st.column_config.TextColumn("Max Tier"),
    "max_tier_pct": st.column_config.NumberColumn(
        "Max Tier %", format="%.2f%%"
    ),
    "efficiency_pct": st.column_config.NumberColumn(
        "Efficiency %", format="%.2f%%"
    ),
    "tier_increase": st.column_config.NumberColumn("Tier Gain", format="%,.0f"),
}

EGG_CONFIG = {
    "Player": st.column_config.TextColumn("Player"),
    "max_points_without_ascending": st.column_config.NumberColumn(
        "Merge Pts (No Ascend)", format="%,.0f"
    ),
    "points_from_ascending": st.column_config.NumberColumn(
        "Pts From Ascend", format="%,.0f"
    ),
    "ascensions_gained": st.column_config.NumberColumn(
        "Ascensions", format="%,.0f"
    ),
    "leftover_eggshells": st.column_config.NumberColumn(
        "Leftover Eggshells", format="%,.0f"
    ),
    "tier_reached": st.column_config.TextColumn("Lvl Reached"),
    "max_tier": st.column_config.TextColumn("Max Rarity"),
    "max_tier_pct": st.column_config.NumberColumn(
        "Max Rarity %", format="%.2f%%"
    ),
    "efficiency_pct": st.column_config.NumberColumn(
        "Efficiency %", format="%.2f%%"
    ),
    "raw_power_gain": st.column_config.TextColumn("Power Gain"),
    "power_increase_pct": st.column_config.NumberColumn(
        "Power Gain %", format="%.2f%%"
    ),
}

MOUNT_CONFIG = {
    "Player": st.column_config.TextColumn("Player"),
    "max_summon_points_without_ascending": st.column_config.NumberColumn(
        "Summon Pts (No Ascend)", format="%,.0f"
    ),
    "max_merge_points_without_ascending": st.column_config.NumberColumn(
        "Merge Pts (No Ascend)", format="%,.0f"
    ),
    "summon_points_from_ascending": st.column_config.NumberColumn(
        "Summon Pts (Ascend)", format="%,.0f"
    ),
    "merge_points_from_ascending": st.column_config.NumberColumn(
        "Merge Pts (Ascend)", format="%,.0f"
    ),
    "ascensions_gained": st.column_config.NumberColumn(
        "Ascensions", format="%,.0f"
    ),
    "leftover_mount_clockwinders": st.column_config.NumberColumn(
        "Leftover Clockwinders", format="%,.0f"
    ),
    "tier_reached": st.column_config.TextColumn("Lvl Reached"),
    "max_tier": st.column_config.TextColumn("Max Rarity"),
    "max_tier_pct": st.column_config.NumberColumn(
        "Max Rarity %", format="%.2f%%"
    ),
    "raw_power_gain": st.column_config.TextColumn("Power Gain"),
    "power_increase_pct": st.column_config.NumberColumn(
        "Power Gain %", format="%.2f%%"
    ),
}

# --- HAMMERS ---
h1, h2 = st.columns(2, wrap=False)
h1.metric("Total Hammers", f"{total_hammers:,}")
h2.metric("Hammer Points", f"{total_hammer_points:,}")

with st.expander("Hammer points details", expanded=False):
  if hammer_df.empty:
    st.info("No player hammer data available yet.")
  else:
    st.dataframe(
        hammer_df,
        column_order=["player_name", "hammers", "hammer_points"],
        column_config=HAMMER_CONFIG,
        width="stretch",
        hide_index=True,
    )

st.divider()

# --- SKILLS ---
s1, s2 = st.columns(2, wrap=False)
s1.metric("Skill Pts Without Ascending", f"{total_skill_no_asc:,.0f}")
s2.metric("Skill Pts From Ascending", f"{total_skill_from_asc:,.0f}")

with st.expander("Skills points details", expanded=False):
  st.subheader("Skill Points Summary")
  if skill_sim_df.empty:
    st.info("No player skill data available yet.")
  else:
    st.dataframe(
        skill_sim_df,
        column_order=[
            "Player",
            "max_points_without_ascending",
            "points_from_ascending",
            "ascensions_gained",
            "leftover_skill_tickets",
            "tier_reached",
            "max_tier",
            "max_tier_pct",
            "efficiency_pct",
            "tier_increase",
        ],
        column_config=SKILL_CONFIG,
        width="stretch",
        hide_index=True,
    )

  st.subheader("Eligible Skill Ascensions (Sorted by Number of Tiers Gained)")
  if skill_ascend_df.empty:
    st.info("No players currently have enough summons to safely ascend skills.")
  else:
    st.dataframe(
        skill_ascend_df,
        column_order=[
            "Player",
            "tier_increase",
            "points_from_ascending",
            "ascensions_gained",
            "tier_reached",
            "max_tier",
            "max_tier_pct",
            "leftover_skill_tickets",
        ],
        column_config=SKILL_CONFIG,
        width="stretch",
        hide_index=True,
    )

st.divider()

# --- EGGS & PETS ---
e1, e2 = st.columns(2, wrap=False)
e1.metric("Max Egg Merger Pts Without Ascending", f"{total_egg_no_asc:,.0f}")
e2.metric("Egg Pts From Ascending", f"{total_egg_from_asc:,.0f}")

with st.expander("Eggs & Pets Summary", expanded=False):
  st.metric("No of players available to ascend", f"{total_egg_ascend_players}")
  st.subheader("Egg Merger & Ascension Summary")
  if egg_sim_df.empty:
    st.info("No player egg data available yet.")
  else:
    st.dataframe(
        egg_sim_df,
        column_order=[
            "Player",
            "max_points_without_ascending",
            "points_from_ascending",
            "ascensions_gained",
            "leftover_eggshells",
            "tier_reached",
            "max_tier",
            "max_tier_pct",
            "efficiency_pct",
            "raw_power_gain",
            "power_increase_pct",
        ],
        column_config=EGG_CONFIG,
        width="stretch",
        hide_index=True,
    )

  st.subheader("Eligible Pet Ascensions (Sorted by power gain as percentage)")
  if egg_ascend_df.empty:
    st.info(
        "No players currently have enough eggshells/summons to safely ascend pets."
    )
  else:
    st.dataframe(
        egg_ascend_df,
        column_order=[
            "Player",
            "raw_power_gain",
            "power_increase_pct",
            "ascensions_gained",
            "tier_reached",
            "max_tier",
            "max_tier_pct",
            "points_from_ascending",
            "leftover_eggshells",
        ],
        column_config=EGG_CONFIG,
        width="stretch",
        hide_index=True,
    )

st.divider()

# --- MOUNTS ---
m1, m2 = st.columns(2, wrap=False, vertical_alignment="bottom")
m1.metric(
    "Mount Summon Pts Without Ascensions", f"{total_mount_summon_no_asc:,.0f}"
)
m1.metric(
    "Mount Merge Pts Without Ascensions", f"{total_mount_merge_no_asc:,.0f}"
)
m2.metric(
    "Maximum Mount Pts From Ascensions",
    f"{(total_mount_summon_from_asc + total_mount_merge_from_asc):,.0f}",
)

with st.expander("Mounts Points Details", expanded=False):
  st.metric("Players Able to Ascend Mounts", f"{total_mount_ascend_players}")
  st.subheader("Mount Points Summary")
  if mount_sim_df.empty:
    st.info("No player mount data available yet.")
  else:
    st.dataframe(
        mount_sim_df,
        column_order=[
            "Player",
            "max_summon_points_without_ascending",
            "max_merge_points_without_ascending",
            "summon_points_from_ascending",
            "merge_points_from_ascending",
            "ascensions_gained",
            "leftover_mount_clockwinders",
            "tier_reached",
            "max_tier",
            "max_tier_pct",
            "raw_power_gain",
            "power_increase_pct",
        ],
        column_config=MOUNT_CONFIG,
        width="stretch",
        hide_index=True,
    )

  st.subheader("Eligible Mount Ascensions (Sorted by power gain as percentage)")
  if mount_ascend_df.empty:
    st.info(
        "No players currently have enough clockwinders to safely ascend mounts."
    )
  else:
    st.dataframe(
        mount_ascend_df,
        column_order=[
            "Player",
            "raw_power_gain", 
            "power_increase_pct",
            "ascensions_gained",
            "tier_reached",
            "max_tier",
            "max_tier_pct",
            "summon_points_from_ascending",
            "merge_points_from_ascending",
            "leftover_mount_clockwinders",
        ],
        column_config=MOUNT_CONFIG,
        width="stretch",
        hide_index=True,
    )
