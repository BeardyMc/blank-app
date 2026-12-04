import streamlit as st
from pvp_utils import load_player_resources
from summon_maths import (
    compute_egg_pillar,
    compute_mount_pillar,
    compute_player_summary,
    compute_skill_pillar,
    compute_hammer_pillar, 
    load_summon_tables,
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

hammer_df = compute_hammer_pillar(players_df)

total_hammers = (
    int(hammer_df["hammers"].sum()) if not hammer_df.empty else 0
)
total_hammer_points = (
    float(hammer_df["hammer_points"].sum()) if not hammer_df.empty else 0.0
)

summary_df = compute_player_summary(players_df, summon_tables)
skill_df, skill_map = summon_tables["skill"]
egg_df, egg_map = summon_tables["egg"]
mount_df, mount_map = summon_tables["mount"]

_, skill_ascend_df = compute_skill_pillar(players_df, skill_df, skill_map)
_, egg_ascend_df = compute_egg_pillar(players_df, egg_df, egg_map)
_, mount_ascend_df = compute_mount_pillar(players_df, mount_df, mount_map)

total_skill_no_asc = summary_df["Skill ticket points without ascending"].sum()
total_skill_if_asc = summary_df["Skill ticket points if ascend"].sum()
total_egg_no_asc = summary_df["Egg Points from mergers"].sum()
total_egg_ascend_players = len(egg_ascend_df)
total_mount_summon_no_asc = summary_df["Mount summon points without ascending"].sum()
total_mount_merge_no_asc = summary_df["Mount merge points without ascending"].sum()
total_mount_ascend_pts = summary_df["Ascending mounts points"].sum()
total_mount_ascend_players = len(mount_ascend_df)

m1, m2 = st.columns(2, wrap=False)
m_ham_1.metric("Total Hammers", f"{total_hammers:,}")
m_ham_2.metric("Hammer Points", f"{total_hammer_points:,.2f}")
m1.metric("Skill Pts (No Ascend)", f"{total_skill_no_asc:,.0f}")
m2.metric("Skill Pts (If Ascend)", f"{total_skill_if_asc:,.0f}")
m1.metric("Egg Merger Pts", f"{total_egg_no_asc:,.0f}")
m2.metric("Players Able to Ascend Pets", f"{total_egg_ascend_players}")
m1.metric("Mount Summon Pts (No Ascend)", f"{total_mount_summon_no_asc:,.0f}")
m1.metric("Mount Merge Pts (No Ascend)", f"{total_mount_merge_no_asc:,.0f}")
m2.metric("Ascending Mounts Points", f"{total_mount_ascend_pts:,.0f}")
m2.metric("Players Able to Ascend Mounts",f"{total_mount_ascend_players}") 

with st.expander("Hammers", expanded=False):
  if hammer_df.empty:
    st.info("No player hammer data available yet.")
  else:
    st.dataframe(
        hammer_df.sort_values("hammer_points", ascending=False),
        use_container_width=True,
        hide_index=True,
    )

with st.expander("Skills", expanded=False):
  st.subheader("Skill Points Summary")
  st.dataframe(
      summary_df[[
          "player_name",
          "Skill ticket points without ascending",
          "Skill ticket points if ascend",
      ]],
      use_container_width=True,
      hide_index=True,
  )

  st.subheader("Eligible Skill Ascensions (Sorted by Efficiency)")
  if skill_ascend_df.empty:
    st.info("No players currently have enough summons to safely ascend skills.")
  else:
    st.dataframe(skill_ascend_df, use_container_width=True, hide_index=True)

with st.expander("Eggs & Pets", expanded=False):
  st.metric("No of players available to ascend", f"{total_egg_ascend_players}")
  st.subheader("Egg Merger Points")
  st.dataframe(
      summary_df[["player_name", "Egg Points from mergers", "Ascend pet tier"]],
      use_container_width=True,
      hide_index=True,
  )

  st.subheader("Eligible Pet Ascensions (Sorted by Efficiency)")
  if egg_ascend_df.empty:
    st.info("No players currently have enough eggshells/summons to safely ascend pets.")
  else:
    st.dataframe(egg_ascend_df, use_container_width=True, hide_index=True)

with st.expander("Mounts", expanded=False):
  st.subheader("Mount Points Summary")
  st.dataframe(
      summary_df[[
          "player_name",
          "Mount summon points without ascending",
          "Mount merge points without ascending",
          "Ascending mounts points",
          "Mount mergers if ascending",
      ]],
      use_container_width=True,
      hide_index=True,
  )

  st.subheader("Eligible Mount Ascensions (Sorted by Efficiency)")
  if mount_ascend_df.empty:
    st.info("No players currently have enough clockwinders to safely ascend mounts.")
  else:
    st.dataframe(mount_ascend_df, use_container_width=True, hide_index=True)
