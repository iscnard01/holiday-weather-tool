import streamlit as st
from datetime import date
from weather import fetch_and_parse, geocode_location, WeatherServiceError
from scoring import decide_trip
from reporting import format_report, build_day_summary
from config import FIXED_LATITUDE, FIXED_LONGITUDE, FIXED_TIMEZONE

st.set_page_config(page_title="Trip Decider", page_icon="🌤️")
st.title("🌤️ Should we go?")

# Inputs
col1, col2 = st.columns(2)
with col1:
    arrival = st.date_input("Arrival date", value=date.today())
with col2:
    nights = st.number_input("Nights", min_value=1, max_value=10, value=2)

location_mode = st.radio(
    "Location",
    ["Rosbeg (default)", "Search for somewhere else"],
    horizontal=True,
)

if location_mode == "Rosbeg (default)":
    location_info = {
        "name": "Rosbeg", "admin1": "Donegal", "country": "Ireland",
        "latitude": FIXED_LATITUDE, "longitude": FIXED_LONGITUDE,
        "timezone": FIXED_TIMEZONE,
    }
else:
    query = st.text_input("Place name", "")
    location_info = None
    if query:
        try:
            location_info = geocode_location(query)
            st.caption(f"Found: {location_info['name']}, {location_info['country']}")
        except (ValueError, WeatherServiceError) as e:
            st.error(str(e))

# Run
if st.button("Decide", type="primary", disabled=location_info is None):
    with st.spinner("Fetching forecast..."):
        try:
            rows = fetch_and_parse(
                location_info["latitude"],
                location_info["longitude"],
                timezone=location_info["timezone"],
            )
            result = decide_trip(rows, arrival, int(nights))
        except WeatherServiceError as e:
            st.error(f"Weather service problem: {e}")
            st.stop()
        except ValueError as e:
            st.error(str(e))
            st.stop()

    # Headline
    rec = result["recommendation"]
    colour = {"GO": "🟢", "PROBABLY GO": "🟢", "BORDERLINE": "🟡", "DON'T GO": "🔴"}
    st.header(f"{colour.get(rec, '')} {rec}")
    st.metric("Stay score", f"{result['avg_score']}/100")

    # Day-by-day
    st.subheader("Day-by-day")
    for day in result["days"]:
        with st.expander(
            f"{day['date'].strftime('%a %d %b')} — "
            f"{day['classification']} ({day['score']}/100)"
        ):
            c1, c2, c3 = st.columns(3)
            c1.metric("Temp", f"{day['avg_temp']}°C")
            c2.metric("Wind", f"{day['avg_wind']} mph")
            c3.metric("Rain", f"{day['total_precip']} mm")
            st.write(build_day_summary(day))
            if day["best_window"]:
                st.info(f"Best outdoor window: {day['best_window']}")