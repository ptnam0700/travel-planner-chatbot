import streamlit as st
import openai
import json
import os
import geocoder
import warnings
import logging
from datetime import datetime
from dotenv import load_dotenv
from typing import Dict, Any

# Suppress SSL warnings for better user experience
warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL 1.1.1+")

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('travel_chatbot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

load_dotenv()

st.set_page_config(
    page_title="Travel Planner Chatbot",
    page_icon="✈️",
    layout="wide"
)

def get_weather(location: str, date: str) -> str:
    """Get weather information for a specific location and date."""
    weather_data = {
        "Paris": {"temp": "22°C", "condition": "Sunny", "humidity": "65%"},
        "Tokyo": {"temp": "18°C", "condition": "Partly cloudy", "humidity": "70%"},
        "New York": {"temp": "25°C", "condition": "Clear", "humidity": "60%"},
        "London": {"temp": "15°C", "condition": "Rainy", "humidity": "85%"},
        "Barcelona": {"temp": "26°C", "condition": "Sunny", "humidity": "55%"}
    }
    
    weather = weather_data.get(location, {"temp": "20°C", "condition": "Pleasant", "humidity": "70%"})
    return f"Weather in {location} on {date}: {weather['temp']}, {weather['condition']}, Humidity: {weather['humidity']}"

def find_hotels(location: str, budget: str = "medium") -> str:
    """Find hotel recommendations for a location based on budget."""
    hotels_data = {
        "Paris": {
            "low": ["Hotel des Arts", "Hotel Jeanne d'Arc"],
            "medium": ["Hotel Malte Opera", "Hotel Saint-Louis en l'Isle"],
            "high": ["Le Meurice", "Hotel Plaza Athenee"]
        },
        "Tokyo": {
            "low": ["Sakura Hotel", "Khaosan Tokyo"],
            "medium": ["Hotel Gracery Shinjuku", "Shibuya Excel Hotel"],
            "high": ["Park Hyatt Tokyo", "Mandarin Oriental Tokyo"]
        },
        "New York": {
            "low": ["Pod Hotels", "HI New York City"],
            "medium": ["Hampton Inn Manhattan", "Holiday Inn Express"],
            "high": ["The Plaza", "St. Regis New York"]
        }
    }
    
    hotels = hotels_data.get(location, {}).get(budget, ["Generic Hotel 1", "Generic Hotel 2"])
    return f"Recommended {budget} budget hotels in {location}: {', '.join(hotels)}"

def suggest_activities(location: str, days: int = 3) -> str:
    """Suggest activities and attractions for a location."""
    activities_data = {
        "Paris": [
            "Visit the Eiffel Tower",
            "Explore the Louvre Museum", 
            "Walk along the Seine River",
            "Visit Notre-Dame Cathedral",
            "Stroll through Montmartre",
            "See the Arc de Triomphe"
        ],
        "Tokyo": [
            "Visit Senso-ji Temple",
            "Explore Shibuya Crossing",
            "See cherry blossoms in Ueno Park",
            "Visit Tokyo Skytree",
            "Experience Harajuku culture",
            "Try sushi in Tsukiji Market"
        ],
        "New York": [
            "Visit Times Square",
            "See the Statue of Liberty",
            "Walk through Central Park",
            "Visit the Metropolitan Museum",
            "See a Broadway show",
            "Walk the Brooklyn Bridge"
        ]
    }
    
    activities = activities_data.get(location, [
        "Explore local attractions",
        "Try local cuisine", 
        "Visit museums",
        "Take city tours"
    ])
    
    suggested = activities[:min(days * 2, len(activities))]
    return f"Suggested activities in {location} for {days} days: {', '.join(suggested)}"

def get_user_location() -> str:
    """Get user's current location using geocoder library."""
    
    # Check for manual location override first
    if 'manual_location' in st.session_state and st.session_state.manual_location:
        return f"User location (manual): {st.session_state.manual_location}"
    
    try:
        # Use geocoder's IP-based location detection
        g = geocoder.ip('me')
        
        if g.ok:
            # Get full address or build from components
            city = g.city
            state = g.state
            country_code = g.country
            
            # Map common country codes to full names
            country_map = {
                'VN': 'Vietnam',
                'US': 'United States', 
                'UK': 'United Kingdom',
                'CA': 'Canada',
                'AU': 'Australia',
                'DE': 'Germany',
                'FR': 'France',
                'JP': 'Japan',
                'CN': 'China',
                'IN': 'India'
            }
            
            country = country_map.get(country_code, country_code)
            
            # Build location string
            if city and state and country:
                location = f"{city}, {state}, {country}"
            elif city and country:
                location = f"{city}, {country}"
            elif country:
                location = country
            else:
                location = "Unknown Location"
            
            return f"Detected user location: {location}"
            
    except Exception:
        pass
    
    # Fallback to try another geocoder
    try:
        g = geocoder.freegeoip('me')
        if g.ok and g.city and g.country:
            return f"Detected user location: {g.city}, {g.country}"
        elif g.ok and g.country:
            return f"Detected user location: {g.country}"
    except Exception:
        pass
    
    # Final fallback - return default location
    return "Location detection unavailable (using default): New York, USA"

def extract_trip_details_from_prompt(prompt: str) -> dict:
    """Extract trip planning details from user's natural language prompt."""
    import re
    from datetime import datetime, timedelta
    
    details = {
        'destination': None,
        'duration': None,
        'start_date': None,
        'budget': None,
        'missing_fields': []
    }
    
    prompt_lower = prompt.lower()
    
    # Extract destination (look for "to [destination]" patterns)
    destination_patterns = [
        r'to\s+([^,\s]+(?:\s+[^,\s]+)*?)(?:\s+starting|\s+for|\s+with|\s*,|$)',
        r'visit\s+([^,\s]+(?:\s+[^,\s]+)*?)(?:\s+starting|\s+for|\s+with|\s*,|$)',
        r'go\s+to\s+([^,\s]+(?:\s+[^,\s]+)*?)(?:\s+starting|\s+for|\s+with|\s*,|$)',
    ]
    
    for pattern in destination_patterns:
        match = re.search(pattern, prompt_lower)
        if match:
            details['destination'] = match.group(1).strip().title()
            break
    
    # Extract duration (look for number + "day" patterns)
    duration_patterns = [
        r'(\d+)[\s-]*day',
        r'(\d+)[\s-]*night',
        r'for\s+(\d+)\s+day',
    ]
    
    for pattern in duration_patterns:
        match = re.search(pattern, prompt_lower)
        if match:
            details['duration'] = int(match.group(1))
            break
    
    # Extract start date (look for various date patterns)
    date_patterns = [
        r'starting\s+(next\s+\w+)',
        r'starting\s+(tomorrow)',
        r'starting\s+(\w+\s+\d+)',
        r'on\s+(\w+\s+\d+)',
        r'(\w+\s+\d+(?:th|st|nd|rd)?)',
    ]
    
    for pattern in date_patterns:
        match = re.search(pattern, prompt_lower)
        if match:
            date_str = match.group(1).strip()
            # Simple date parsing (you could make this more sophisticated)
            if 'tomorrow' in date_str:
                details['start_date'] = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
            elif 'next monday' in date_str:
                # Calculate next Monday
                today = datetime.now()
                days_ahead = 0 - today.weekday()
                if days_ahead <= 0:
                    days_ahead += 7
                details['start_date'] = (today + timedelta(days_ahead)).strftime('%Y-%m-%d')
            else:
                # For now, use a default future date
                details['start_date'] = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
            break
    
    # Extract budget
    budget_patterns = [
        r'(low|budget|cheap)\s+budget',
        r'(medium|mid|moderate)\s+budget',
        r'(high|luxury|expensive)\s+budget',
        r'budget\s+(low|medium|high)',
    ]
    
    for pattern in budget_patterns:
        match = re.search(pattern, prompt_lower)
        if match:
            budget_word = match.group(1)
            if budget_word in ['low', 'budget', 'cheap']:
                details['budget'] = 'low'
            elif budget_word in ['medium', 'mid', 'moderate']:
                details['budget'] = 'medium'
            elif budget_word in ['high', 'luxury', 'expensive']:
                details['budget'] = 'high'
            break
    
    # Check for missing required fields
    if not details['destination']:
        details['missing_fields'].append('destination')
    if not details['duration']:
        details['missing_fields'].append('duration')
    if not details['start_date']:
        details['missing_fields'].append('start_date')
    
    # Set default budget if not specified
    if not details['budget']:
        details['budget'] = 'medium'  # Default budget
    
    return details

def get_travel_distance_info(origin: str, destination: str) -> str:
    """Get travel information between origin and destination."""
    # Mock distance and travel time data
    travel_data = {
        ("New York, USA", "Paris"): {"distance": "3,625 miles", "flight_time": "7-8 hours", "time_diff": "+6 hours"},
        ("New York, USA", "Tokyo"): {"distance": "6,760 miles", "flight_time": "14 hours", "time_diff": "+14 hours"},
        ("New York, USA", "London"): {"distance": "3,470 miles", "flight_time": "7 hours", "time_diff": "+5 hours"},
        ("London, UK", "Paris"): {"distance": "214 miles", "flight_time": "1 hour", "time_diff": "+1 hour"},
        ("London, UK", "Tokyo"): {"distance": "5,956 miles", "flight_time": "11-12 hours", "time_diff": "+9 hours"},
    }
    
    key = (origin, destination)
    travel_info = travel_data.get(key, {"distance": "Unknown", "flight_time": "Varies", "time_diff": "Check timezone"})
    
    return f"Travel from {origin} to {destination}: {travel_info['distance']}, Flight time: {travel_info['flight_time']}, Time difference: {travel_info['time_diff']}"

def get_travel_functions():
    """Define the functions that OpenAI can call."""
    return [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get weather information for a specific location and date",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {
                            "type": "string",
                            "description": "The city or location to get weather for"
                        },
                        "date": {
                            "type": "string",
                            "description": "The date for weather information (YYYY-MM-DD format)"
                        }
                    },
                    "required": ["location", "date"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "find_hotels",
                "description": "Find hotel recommendations for a location based on budget",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {
                            "type": "string",
                            "description": "The city or location to find hotels in"
                        },
                        "budget": {
                            "type": "string",
                            "enum": ["low", "medium", "high"],
                            "description": "Budget level for hotel recommendations"
                        }
                    },
                    "required": ["location"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "suggest_activities",
                "description": "Suggest activities and attractions for a location",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {
                            "type": "string",
                            "description": "The city or location to suggest activities for"
                        },
                        "days": {
                            "type": "integer",
                            "description": "Number of days for the trip"
                        }
                    },
                    "required": ["location"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_user_location",
                "description": "Get the user's current location to provide travel planning context",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_travel_distance_info",
                "description": "Get travel distance, flight time, and timezone information between origin and destination",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "origin": {
                            "type": "string",
                            "description": "The origin city/location"
                        },
                        "destination": {
                            "type": "string",
                            "description": "The destination city/location"
                        }
                    },
                    "required": ["origin", "destination"]
                }
            }
        }
    ]

def execute_function(function_name: str, arguments: Dict[str, Any]) -> str:
    """Execute a function call and return the result."""
    logger.info(f"📞 Executing function: {function_name} with arguments: {arguments}")
    
    try:
        if function_name == "get_weather":
            result = get_weather(**arguments)
        elif function_name == "find_hotels":
            result = find_hotels(**arguments)
        elif function_name == "suggest_activities":
            result = suggest_activities(**arguments)
        elif function_name == "get_user_location":
            result = get_user_location()
        elif function_name == "get_travel_distance_info":
            result = get_travel_distance_info(**arguments)
        else:
            result = f"Unknown function: {function_name}"
            logger.error(f"❌ Unknown function called: {function_name}")
            
        logger.info(f"✅ Function {function_name} completed successfully")
        logger.debug(f"Function result: {result}")
        return result
        
    except Exception as e:
        logger.error(f"❌ Error executing function {function_name}: {str(e)}")
        return f"Error executing {function_name}: {str(e)}"

def main():
    st.title("✈️ Travel Planner Chatbot")
    st.markdown("### 🌟 Get a detailed travel plan:")
    st.markdown("**💬 Just tell me your travel plans** - I'll extract the details and create a comprehensive itinerary!")
    st.markdown("👈 **Check the sidebar** for required information and examples")
    
    # Show example prompt if user clicked a button
    if 'example_prompt' in st.session_state:
        st.info(f"💡 **Try this example:** {st.session_state['example_prompt']}")
        if st.button("❌ Clear Example"):
            del st.session_state['example_prompt']
            st.rerun()
    
    # Initialize session state
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "openai_client" not in st.session_state:
        # Initialize Azure OpenAI client from environment variables
        try:
            client = openai.OpenAI(
                base_url=os.getenv("AZURE_OPENAI_ENDPOINT"),
                api_key=os.getenv("AZURE_OPENAI_API_KEY")
            )
            st.session_state.openai_client = client
        except Exception as e:
            st.error(f"❌ Error initializing Azure OpenAI client: {e}")
            st.error("Please check your .env file has AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY")
            st.session_state.openai_client = None
    
    # Sidebar with trip planning checklist
    with st.sidebar:
        st.markdown("### ✅ Trip Planning Checklist")
        st.markdown("*Include these in your message for detailed plans*")
        
        # Checklist
        st.markdown("**📍 Destination**")
        st.markdown("↳ *Example: 'Plan a trip to **Paris, France**'*")
        
        st.markdown("**📅 Duration**")
        st.markdown("↳ *Example: 'Plan a **5-day** trip'*")
        
        st.markdown("**🗓️ Start Date**")
        st.markdown("↳ *Example: 'starting **August 15th**'*")
        
        st.markdown("**💰 Budget (optional)**")
        st.markdown("↳ *Example: 'with **medium budget**'*")
        
        st.markdown("---")
        st.markdown("### 💬 Complete Example:")
        st.code("Plan a 5-day trip to Paris, France starting August 15th with medium budget")
        
        st.markdown("### 🎯 Quick Examples:")
        if st.button("📋 Paris Example"):
            st.session_state['example_prompt'] = "Plan a 5-day trip to Paris, France starting next Monday with medium budget"
        
        if st.button("📋 Tokyo Example"):
            st.session_state['example_prompt'] = "Plan a 3-day trip to Tokyo, Japan starting August 20th with high budget"
        
        if st.button("📋 Simple Example"):
            st.session_state['example_prompt'] = "Plan a 7-day trip to Barcelona starting tomorrow"
        
        st.markdown("---")
        st.markdown("### 📍 Current Location")
        
        # Show current detected location
        if st.button("🔄 Detect My Location"):
            with st.spinner("Detecting location..."):
                # Clear any previous manual location
                if 'manual_location' in st.session_state:
                    del st.session_state['manual_location']
                
                # Get fresh location
                location = get_user_location()
                st.success(f"📍 {location}")
        
        # Manual location override
        manual_location = st.text_input("Override Current Location", placeholder="e.g., New York, USA")
        if manual_location:
            st.session_state['manual_location'] = manual_location
            st.success(f"📍 Manual Location: {manual_location}")
        elif st.button("Clear Manual Location"):
            if 'manual_location' in st.session_state:
                del st.session_state['manual_location']
                st.rerun()
        
        st.markdown("---")
        st.markdown("### Debug Logs")
        if st.button("📋 Show Recent Logs"):
            try:
                with open('travel_chatbot.log', 'r') as f:
                    logs = f.readlines()
                    recent_logs = logs[-20:]  # Show last 20 lines
                    st.text_area("Recent Log Entries", "\n".join(recent_logs), height=200)
            except FileNotFoundError:
                st.info("No log file found yet. Start chatting to generate logs!")
        
        if st.button("🗑️ Clear Logs"):
            try:
                open('travel_chatbot.log', 'w').close()
                st.success("Logs cleared!")
            except Exception as e:
                st.error(f"Error clearing logs: {e}")
    
    # Display chat messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    
    # Chat input
    if prompt := st.chat_input("Ask me about your travel plans..."):
        logger.info(f"💬 User message received: {prompt}")
        
        if not st.session_state.openai_client:
            logger.error("❌ OpenAI client not configured")
            st.error("Please configure Azure OpenAI in your .env file.")
            return
        
        # Check if this is a detailed trip planning request
        trip_planning_keywords = ["plan", "trip", "travel", "itinerary", "schedule", "visit", "go to"]
        is_trip_planning = any(keyword in prompt.lower() for keyword in trip_planning_keywords)
        
        if is_trip_planning:
            # Extract trip details from the user's message
            trip_details = extract_trip_details_from_prompt(prompt)
            logger.info(f"🔍 Extracted trip details: {trip_details}")
            
            # Check for missing required fields
            if trip_details['missing_fields']:
                missing = trip_details['missing_fields']
                with st.chat_message("assistant"):
                    st.markdown("🎯 **I need a bit more information to create your detailed travel plan!**")
                    st.markdown(f"Your message: *'{prompt}'*")
                    st.markdown("**Missing information:**")
                    
                    if 'destination' in missing:
                        st.markdown("❌ **Destination** - Where do you want to go? (e.g., 'to Paris, France')")
                    if 'duration' in missing:
                        st.markdown("❌ **Duration** - How many days? (e.g., '5-day trip')")
                    if 'start_date' in missing:
                        st.markdown("❌ **Start Date** - When? (e.g., 'starting tomorrow' or 'starting August 15th')")
                    
                    st.markdown("**💡 Try rephrasing like this:**")
                    example_dest = trip_details['destination'] or '[destination]'
                    example_days = trip_details['duration'] or '[X]'
                    example_date = 'starting [date]' if not trip_details['start_date'] else f"starting {trip_details['start_date']}"
                    
                    st.code(f"Plan a {example_days}-day trip to {example_dest} {example_date}")
                    st.markdown("Then I can create your comprehensive travel plan! 🚀")
                return
            else:
                # Store extracted details for use in system prompt
                st.session_state['current_trip'] = trip_details
                logger.info(f"✅ Complete trip details extracted and saved: {trip_details}")
            
        # Add user message to chat
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Generate response
        with st.chat_message("assistant"):
            with st.spinner("Planning your trip..."):
                try:
                    # Check if user has provided trip details
                    trip_info = ""
                    if 'current_trip' in st.session_state:
                        details = st.session_state['current_trip']
                        trip_info = f"""

EXTRACTED TRIP DETAILS FROM USER MESSAGE:
- Destination: {details['destination']}
- Duration: {details['duration']} days
- Start Date: {details['start_date']}
- Budget Level: {details['budget']}

Use these EXACT details for function calls instead of guessing parameters."""
                    
                    # Prepare messages for OpenAI
                    messages = [
                        {"role": "system", "content": f"""You are a travel planning assistant. You MUST call multiple functions simultaneously when planning trips.

AVAILABLE FUNCTIONS:
1. get_user_location() - Get user's current location
2. get_weather(location, date) - Get weather info (use YYYY-MM-DD format)
3. find_hotels(location, budget) - Find hotels ("low", "medium", "high" budget)
4. suggest_activities(location, days) - Get activities for number of days
5. get_travel_distance_info(origin, destination) - Get travel distance/time

{trip_info}

IMPORTANT: For trip planning requests, you MUST call ALL relevant functions in a SINGLE response. Do NOT call them one by one.

If user has provided trip details in the sidebar form, use those exact details for function calls:
- Use the specified destination, duration, start_date, and budget
- Call get_weather() with the destination and start_date
- Call find_hotels() with the destination and budget level
- Call suggest_activities() with destination and duration

Example when trip details are provided:
You MUST call these functions ALL AT ONCE:
- get_user_location()
- get_weather("[destination]", "[start_date]")  
- find_hotels("[destination]", "[budget]")
- suggest_activities("[destination]", [duration])
- get_travel_distance_info("user_location", "[destination]")

ALWAYS call multiple functions together for complete travel information. Never call just one function when multiple are needed."""},
                    ] + st.session_state.messages
                    
                    logger.info(f"🤖 Sending request to OpenAI with {len(messages)} messages")
                    logger.info(f"🔧 Available functions: {[f['function']['name'] for f in get_travel_functions()]}")
                    
                    # Make initial API call with function calling
                    response = st.session_state.openai_client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=messages,
                        tools=get_travel_functions(),
                        tool_choice="auto",
                        temperature=0.7
                    )
                    
                    assistant_message = response.choices[0].message
                    logger.info(f"📨 Received response from OpenAI")
                    
                    # Log what OpenAI decided to do
                    if assistant_message.tool_calls:
                        function_names = [tc.function.name for tc in assistant_message.tool_calls]
                        logger.info(f"🔧 OpenAI decided to call {len(assistant_message.tool_calls)} functions: {function_names}")
                        
                        # Log each function call details
                        for i, tool_call in enumerate(assistant_message.tool_calls):
                            logger.info(f"   Function {i+1}: {tool_call.function.name}({tool_call.function.arguments})")
                    else:
                        logger.info("💭 OpenAI decided NOT to call any functions")
                        if assistant_message.content:
                            logger.info(f"   Direct response: {assistant_message.content[:100]}...")
                    
                    # Debug: Show what OpenAI decided to do
                    if assistant_message.tool_calls:
                        st.info(f"🔧 OpenAI is calling {len(assistant_message.tool_calls)} functions")
                    else:
                        st.info("💬 OpenAI responded without calling functions")
                    
                    # Handle multiple tool calls (batching)
                    if assistant_message.tool_calls:
                        # Add assistant message with tool calls
                        messages.append({
                            "role": "assistant",
                            "content": assistant_message.content,
                            "tool_calls": assistant_message.tool_calls
                        })
                        
                        # Process all tool calls in batch
                        st.info(f"🔄 Processing {len(assistant_message.tool_calls)} functions...")
                        logger.info(f"🔄 Starting execution of {len(assistant_message.tool_calls)} functions...")
                        
                        for i, tool_call in enumerate(assistant_message.tool_calls):
                            function_name = tool_call.function.name
                            function_args = json.loads(tool_call.function.arguments)
                            logger.info(f"🔄 Executing function {i+1}/{len(assistant_message.tool_calls)}: {function_name}")
                            
                            function_result = execute_function(function_name, function_args)
                            
                            # Add function result to messages
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "content": function_result
                            })
                            logger.info(f"✅ Function {function_name} result added to messages")
                        
                        # Get final response after all function calls, with possibility of more function calls
                        logger.info(f"🤖 Sending second request to OpenAI after function execution")
                        final_response = st.session_state.openai_client.chat.completions.create(
                            model="gpt-4o-mini",
                            messages=messages,
                            tools=get_travel_functions(),
                            tool_choice="auto",
                            temperature=0.7
                        )
                        
                        final_message = final_response.choices[0].message
                        logger.info(f"📨 Received second response from OpenAI")
                        
                        # Check if OpenAI wants to call more functions
                        if final_message.tool_calls:
                            additional_functions = [tc.function.name for tc in final_message.tool_calls]
                            logger.info(f"🔧 OpenAI wants to call {len(final_message.tool_calls)} ADDITIONAL functions: {additional_functions}")
                            st.info(f"🔧 OpenAI is calling {len(final_message.tool_calls)} additional functions")
                            
                            # Add second round of function calls
                            messages.append({
                                "role": "assistant", 
                                "content": final_message.content,
                                "tool_calls": final_message.tool_calls
                            })
                            
                            # Execute second round
                            logger.info(f"🔄 Starting second round of function execution...")
                            for i, tool_call in enumerate(final_message.tool_calls):
                                function_name = tool_call.function.name
                                function_args = json.loads(tool_call.function.arguments)
                                logger.info(f"🔄 Second round - Executing function {i+1}/{len(final_message.tool_calls)}: {function_name}")
                                
                                function_result = execute_function(function_name, function_args)
                                
                                messages.append({
                                    "role": "tool",
                                    "tool_call_id": tool_call.id,
                                    "content": function_result
                                })
                            
                            # Get final response after second round
                            logger.info(f"🤖 Sending final request to OpenAI after second function round")
                            final_response = st.session_state.openai_client.chat.completions.create(
                                model="gpt-4o-mini",
                                messages=messages,
                                temperature=0.7
                            )
                            final_content = final_response.choices[0].message.content
                            logger.info(f"📨 Received final response from OpenAI")
                        else:
                            logger.info(f"✅ No additional functions needed - using response as final content")
                            final_content = final_message.content
                    else:
                        logger.info(f"💭 No functions were called - using direct response")
                        final_content = assistant_message.content
                    
                    logger.info(f"✅ Final response ready, length: {len(final_content)} characters")
                    st.markdown(final_content)
                    
                    # Add assistant response to chat
                    st.session_state.messages.append({"role": "assistant", "content": final_content})
                    logger.info(f"💾 Response saved to chat history")
                    
                except Exception as e:
                    logger.error(f"❌ CRITICAL ERROR in chat processing: {str(e)}")
                    logger.exception("Full error traceback:")
                    st.error(f"Error: {e}")

if __name__ == "__main__":
    main()