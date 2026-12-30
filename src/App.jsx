import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { supabase } from "./supabaseClient";
import { Upload, MapPin, Users, DollarSign, Loader2, Plane, AlertTriangle, X, Save, LogOut, Hotel, MapPinIcon } from "lucide-react";
import ItineraryMap from "./components/ItineraryMap";

// Backend address. Override with VITE_API_URL in .env if it runs elsewhere.
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

// Weather options for the itinerary. "live" uses the real forecast; the others
// are mock scenarios from backend/demo_data.py, handy for demos.
const WEATHER_OPTIONS = [
    { value: "live", label: "Live forecast" },
    { value: "rain_day1", label: "Demo: rain all of Day 1" },
    { value: "rain_afternoons", label: "Demo: storms every afternoon" },
    { value: "clear", label: "Demo: clear every day" },
];

const vibeOf = (itin) => itin?.vibe || itin?.vibes?.[0] || "tourist";

function App() {
    const [images, setImages] = useState([]);
    const [destination, setDestination] = useState("");
    const [days, setDays] = useState(3);
    const [budget, setBudget] = useState("");
    const [loading, setLoading] = useState(false);
    const [itinerary, setItinerary] = useState(null);
    const [reportingPlace, setReportingPlace] = useState(null);
    const [alternatives, setAlternatives] = useState({}); // { placeName: [alt1, alt2] }
    const [loadingAlternatives, setLoadingAlternatives] = useState(false);
    const [showingAlternatives, setShowingAlternatives] = useState(null); // placeName with alternatives
    const [showingHotels, setShowingHotels] = useState(null); // { placeName, lat, lon }
    const [hotels, setHotels] = useState({}); // { placeName: [hotel1, hotel2] }
    const [loadingHotels, setLoadingHotels] = useState(false);

    const navigate = useNavigate();
    const [user, setUser] = useState(null);

    // Development mode bypass - skip auth if Supabase is unreachable
    const DEV_MODE = true; // Set to false to enable Supabase auth

    useEffect(() => {
        if (DEV_MODE) {
            // Skip auth in development mode
            setUser({ id: 'dev-user', email: 'dev@test.com' });
            return;
        }

        supabase.auth.getSession().then(({ data: { session } }) => {
            setUser(session?.user ?? null);
            if (!session) navigate("/login");
        });

        const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, session) => {
            setUser(session?.user ?? null);
            if (!session) navigate("/login");
        });

        return () => subscription.unsubscribe();
    }, [navigate]);

    const handleSaveItinerary = async () => {
        if (!user || !itinerary) return;

        if (DEV_MODE) {
            // In dev mode, just save to localStorage
            const saved = JSON.parse(localStorage.getItem('itineraries') || '[]');
            saved.push({ destination, vibe: vibeOf(itinerary), days, plan_json: itinerary, timestamp: Date.now() });
            localStorage.setItem('itineraries', JSON.stringify(saved));
            alert("Itinerary saved to localStorage (dev mode)!");
            return;
        }

        try {
            const { error } = await supabase.from('itineraries').insert({
                user_id: user.id,
                destination: destination,
                vibe: vibeOf(itinerary),
                days: days,
                plan_json: itinerary
            });
            if (error) throw error;
            alert("Itinerary saved successfully!");
        } catch (error) {
            console.error("Error saving:", error);
            alert(`Failed to save: ${error.message || JSON.stringify(error)}`);
        }
    };

    const handleLogout = async () => {
        await supabase.auth.signOut();
        navigate("/login");
    };

    const [people, setPeople] = useState(1);
    const [weatherScenario, setWeatherScenario] = useState("live");

    const handleReportIssue = (placeName) => {
        setReportingPlace(placeName);
    };

    const handleViewHotels = async (placeName, lat, lon) => {
        setShowingHotels({ placeName, lat, lon });
        
        // Check if hotels are already cached
        if (hotels[placeName]) {
            return;
        }

        setLoadingHotels(true);

        try {
            const formData = new FormData();
            formData.append("location_name", destination);
            formData.append("lat", lat);
            formData.append("lon", lon);
            formData.append("radius_km", 2);

            console.log("Fetching hotels for:", { placeName, lat, lon });

            const response = await fetch(`${API_URL}/get_hotels`, {
                method: "POST",
                body: formData
            });
            
            if (!response.ok) {
                throw new Error(`Server error: ${response.status} ${response.statusText}`);
            }
            
            const data = await response.json();
            console.log("Hotels response:", data);

            if (!data.hotels || data.hotels.length === 0) {
                setHotels(prev => ({
                    ...prev,
                    [placeName]: [{ name: "No hotels found nearby", type: "N/A" }]
                }));
                setLoadingHotels(false);
                return;
            }

            setHotels(prev => ({
                ...prev,
                [placeName]: data.hotels
            }));

        } catch (error) {
            console.error("Error fetching hotels:", error);
            setHotels(prev => ({
                ...prev,
                [placeName]: [{ name: "Error loading hotels", type: "N/A" }]
            }));
        } finally {
            setLoadingHotels(false);
        }
    };

    const submitIssue = async (issue) => {
        if (!reportingPlace) return;

        const placeName = reportingPlace;
        setReportingPlace(null); // Close modal
        setLoadingAlternatives(true);

        try {
            const formData = new FormData();
            formData.append("place_name", placeName);
            formData.append("issue", issue);
            formData.append("destination", destination);
            formData.append("vibe", vibeOf(itinerary));

            console.log("Fetching alternatives for:", { placeName, issue, destination, vibe: vibeOf(itinerary) });

            const response = await fetch(`${API_URL}/get_alternatives`, {
                method: "POST",
                body: formData
            });
            
            if (!response.ok) {
                throw new Error(`Server error: ${response.status} ${response.statusText}`);
            }
            
            const data = await response.json();
            console.log("Alternatives response:", data);

            if (!data.alternatives || data.alternatives.length === 0) {
                alert("No alternatives found. Please try again.");
                setLoadingAlternatives(false);
                return;
            }

            setAlternatives(prev => ({
                ...prev,
                [placeName]: data.alternatives
            }));
            setShowingAlternatives(placeName);

        } catch (error) {
            console.error("Error fetching alternatives:", error);
            alert(`Failed to find alternatives: ${error.message}`);
        } finally {
            setLoadingAlternatives(false);
        }
    };

    const handleImageUpload = (e) => {
        setImages([...images, ...e.target.files]);
    };

    // opts.demo = true uses the backend's bundled Kochi sample places (no API keys needed).
    const generateItinerary = async (opts = {}) => {
        const isDemo = opts.demo === true;
        const scenario = opts.weatherScenario || weatherScenario;
        if (!isDemo && !destination) {
            alert("Please enter a destination");
            return;
        }

        setLoading(true);
        const formData = new FormData();
        images.forEach((image) => {
            formData.append("files", image);
        });
        formData.append("destination", isDemo ? "Kochi" : destination);
        formData.append("days", days);
        formData.append("demo", isDemo ? "true" : "false");
        formData.append("weather_scenario", scenario);
        formData.append("people", people);
        formData.append("budget", budget);

        try {
            const response = await fetch(`${API_URL}/generate_itinerary`, {
                method: "POST",
                body: formData,
            });
            if (!response.ok) {
                const errData = await response.json().catch(() => ({}));
                console.error("Server Error:", errData);
                alert(errData.detail ? `Couldn't plan the trip: ${errData.detail}` : `Error: ${response.status}`);
                return;
            }
            const data = await response.json();
            if (isDemo) setDestination(data.destination);
            setItinerary(data);
        } catch (error) {
            console.error("Error generating itinerary:", error);
            alert(`Failed to connect to the TravelEase backend at ${API_URL}. Is it running?`);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen bg-gradient-to-br from-neutral-950 via-slate-900 to-neutral-950 text-neutral-200 font-sans">
            {/* Navigation Header */}
            <header className="sticky top-0 z-40 backdrop-blur-md bg-neutral-950/80 border-b border-neutral-800/50">
                <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
                    <div>
                        <h1 className="text-3xl font-bold bg-gradient-to-r from-blue-400 via-cyan-400 to-teal-400 bg-clip-text text-transparent">
                            TravelEase
                        </h1>
                        <p className="text-xs text-neutral-500 mt-1">AI-Powered Travel Planning</p>
                    </div>
                    {user && (
                        <button onClick={handleLogout} className="flex items-center gap-2 px-4 py-2 text-neutral-400 hover:text-blue-300 transition-colors bg-neutral-800/50 rounded-lg hover:bg-neutral-700/50">
                            <LogOut size={16} /> Logout
                        </button>
                    )}
                </div>
            </header>

            <main className="min-h-screen">
                {/* show either input page or itinerary page */}
                {!itinerary ? (
                    <div className="max-w-6xl mx-auto px-6 py-16">
                        {/* Hero Section */}
                        <div className="text-center mb-16">
                            <h2 className="text-5xl font-bold mb-4 bg-gradient-to-r from-blue-300 via-cyan-300 to-teal-300 bg-clip-text text-transparent">
                                Plan Your Perfect Trip
                            </h2>
                            <p className="text-neutral-400 text-lg max-w-2xl mx-auto">
                                Share your travel vision, and let AI create a personalized itinerary tailored to your dreams
                            </p>
                        </div>

                        {/* Main Form Container */}
                        <div className="grid lg:grid-cols-5 gap-8">
                            {/* Left: Image Upload Section */}
                            <div className="lg:col-span-2">
                                <div className="bg-gradient-to-br from-neutral-800/50 to-neutral-900/50 backdrop-blur-sm border border-neutral-700/50 rounded-2xl p-8 h-full flex flex-col justify-center">
                                    <h3 className="text-xl font-semibold mb-6 flex items-center gap-2">
                                        <Upload className="text-blue-400" size={24} />
                                        Your Vision
                                    </h3>
                                    
                                    {/* Upload Area */}
                                    <div className="flex flex-col items-center justify-center border-2 border-dashed border-neutral-600 rounded-xl p-8 text-center hover:border-blue-400 transition-colors cursor-pointer group mb-6">
                                        <input
                                            type="file"
                                            multiple
                                            onChange={handleImageUpload}
                                            className="hidden"
                                            id="file-upload"
                                        />
                                        <label htmlFor="file-upload" className="flex flex-col items-center cursor-pointer w-full">
                                            <div className="mb-3 p-3 bg-blue-500/10 rounded-full group-hover:bg-blue-500/20 transition-colors">
                                                <Upload className="h-8 w-8 text-blue-400" />
                                            </div>
                                            <p className="text-neutral-300 font-medium mb-1">Upload inspiration images</p>
                                            <p className="text-neutral-500 text-sm">Drag & drop or click to browse</p>
                                            <p className="text-neutral-600 text-xs mt-2">PNG, JPG, WebP • Up to 10MB each</p>
                                        </label>
                                    </div>

                                    {/* Image Preview Grid */}
                                    {images.length > 0 && (
                                        <div className="space-y-3">
                                            <p className="text-sm text-neutral-400 font-medium">
                                                {images.length} image{images.length !== 1 ? 's' : ''} uploaded
                                            </p>
                                            <div className="grid grid-cols-2 gap-3">
                                                {images.map((img, i) => (
                                                    <div key={i} className="relative group rounded-lg overflow-hidden">
                                                        <img
                                                            src={URL.createObjectURL(img)}
                                                            className="h-20 w-full object-cover rounded-lg"
                                                        />
                                                        <button
                                                            onClick={() => setImages(images.filter((_, idx) => idx !== i))}
                                                            className="absolute top-1 right-1 bg-red-500/80 hover:bg-red-600 rounded-full p-1 opacity-0 group-hover:opacity-100 transition-opacity"
                                                        >
                                                            <X size={14} className="text-white" />
                                                        </button>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    )}
                                </div>
                            </div>

                            {/* Right: Form Inputs */}
                            <div className="lg:col-span-3">
                                <div className="bg-gradient-to-br from-neutral-800/50 to-neutral-900/50 backdrop-blur-sm border border-neutral-700/50 rounded-2xl p-8">
                                    <h3 className="text-xl font-semibold mb-8">Your Travel Details</h3>

                                    <div className="space-y-6">
                                        {/* Destination Input */}
                                        <div>
                                            <label className="block text-sm font-medium text-neutral-300 mb-3 flex items-center gap-2">
                                                <MapPin size={18} className="text-blue-400" />
                                                Destination
                                            </label>
                                            <input
                                                type="text"
                                                placeholder="e.g., Paris, Tokyo, New York..."
                                                className="w-full bg-neutral-700/30 border border-neutral-600 rounded-xl px-5 py-3.5 text-white placeholder:text-neutral-500 outline-none transition-all duration-300 focus:border-blue-400 focus:bg-neutral-700/50 focus:ring-1 focus:ring-blue-400/20"
                                                value={destination}
                                                onChange={(e) => setDestination(e.target.value)}
                                            />
                                        </div>

                                        {/* Days and People Row */}
                                        <div className="grid grid-cols-2 gap-6">
                                            {/* Days Input */}
                                            <div>
                                                <label className="block text-sm font-medium text-neutral-300 mb-3 flex items-center gap-2">
                                                    <Plane size={18} className="text-teal-400" />
                                                    Days
                                                </label>
                                                <div className="flex items-center gap-3">
                                                    <button
                                                        onClick={() => setDays(Math.max(1, days - 1))}
                                                        className="w-10 h-10 rounded-lg bg-neutral-700/30 border border-neutral-600 hover:border-teal-400 flex items-center justify-center transition-colors"
                                                    >
                                                        −
                                                    </button>
                                                    <input
                                                        type="number"
                                                        className="flex-1 bg-neutral-700/30 border border-neutral-600 rounded-xl px-4 py-3 text-white text-center outline-none transition-all focus:border-teal-400 focus:ring-1 focus:ring-teal-400/20"
                                                        value={days}
                                                        onChange={(e) => setDays(Math.max(1, parseInt(e.target.value) || 1))}
                                                        min="1"
                                                    />
                                                    <button
                                                        onClick={() => setDays(days + 1)}
                                                        className="w-10 h-10 rounded-lg bg-neutral-700/30 border border-neutral-600 hover:border-teal-400 flex items-center justify-center transition-colors"
                                                    >
                                                        +
                                                    </button>
                                                </div>
                                            </div>

                                            {/* People Input */}
                                            <div>
                                                <label className="block text-sm font-medium text-neutral-300 mb-3 flex items-center gap-2">
                                                    <Users size={18} className="text-cyan-400" />
                                                    Travelers
                                                </label>
                                                <div className="flex items-center gap-3">
                                                    <button
                                                        onClick={() => setPeople(Math.max(1, people - 1))}
                                                        className="w-10 h-10 rounded-lg bg-neutral-700/30 border border-neutral-600 hover:border-cyan-400 flex items-center justify-center transition-colors"
                                                    >
                                                        −
                                                    </button>
                                                    <input
                                                        type="number"
                                                        className="flex-1 bg-neutral-700/30 border border-neutral-600 rounded-xl px-4 py-3 text-white text-center outline-none transition-all focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400/20"
                                                        value={people}
                                                        onChange={(e) => setPeople(Math.max(1, parseInt(e.target.value) || 1))}
                                                        min="1"
                                                    />
                                                    <button
                                                        onClick={() => setPeople(people + 1)}
                                                        className="w-10 h-10 rounded-lg bg-neutral-700/30 border border-neutral-600 hover:border-cyan-400 flex items-center justify-center transition-colors"
                                                    >
                                                        +
                                                    </button>
                                                </div>
                                            </div>
                                        </div>

                                        {/* Budget Input */}
                                        <div>
                                            <label className="block text-sm font-medium text-neutral-300 mb-3 flex items-center gap-2">
                                                <DollarSign size={18} className="text-green-400" />
                                                Budget per Person (USD)
                                            </label>
                                            <input
                                                type="text"
                                                placeholder="e.g., $500-1000 or just 500"
                                                className="w-full bg-neutral-700/30 border border-neutral-600 rounded-xl px-5 py-3.5 text-white placeholder:text-neutral-500 outline-none transition-all duration-300 focus:border-green-400 focus:bg-neutral-700/50 focus:ring-1 focus:ring-green-400/20"
                                                value={budget}
                                                onChange={(e) => setBudget(e.target.value)}
                                            />
                                        </div>

                                        {/* Generate Button */}
                                        <button
                                            onClick={() => generateItinerary()}
                                            disabled={loading || !destination}
                                            className="w-full mt-8 px-8 py-4 bg-gradient-to-r from-blue-500 to-cyan-500 hover:from-blue-600 hover:to-cyan-600 text-white rounded-xl font-semibold flex items-center justify-center gap-2 transition-all duration-300 disabled:opacity-50 disabled:cursor-not-allowed hover:shadow-lg hover:shadow-blue-500/20"
                                        >
                                            {loading ? (
                                                <>
                                                    <Loader2 className="animate-spin" size={20} />
                                                    <span>Creating Your Adventure...</span>
                                                </>
                                            ) : (
                                                <>
                                                    <Plane size={20} />
                                                    <span>Generate Itinerary</span>
                                                </>
                                            )}
                                        </button>

                                        {/* Weather source */}
                                        <div className="flex items-center gap-3 text-sm">
                                            <label htmlFor="weather-scenario" className="text-neutral-400">Weather</label>
                                            <select
                                                id="weather-scenario"
                                                value={weatherScenario}
                                                onChange={(e) => setWeatherScenario(e.target.value)}
                                                className="flex-1 bg-neutral-700/30 border border-neutral-600 rounded-lg px-3 py-2 text-white outline-none focus:border-blue-400"
                                            >
                                                {WEATHER_OPTIONS.map((o) => (
                                                    <option key={o.value} value={o.value} className="bg-neutral-800">{o.label}</option>
                                                ))}
                                            </select>
                                        </div>

                                        {/* Demo run: sample Kochi places, works without API keys */}
                                        <button
                                            onClick={() => generateItinerary({ demo: true, weatherScenario: weatherScenario === "live" ? "rain_day1" : weatherScenario })}
                                            disabled={loading}
                                            className="w-full px-8 py-3 border border-cyan-500/50 text-cyan-300 hover:bg-cyan-500/10 rounded-xl font-semibold transition-all duration-300 disabled:opacity-50"
                                        >
                                            Try the demo trip (Kochi{weatherScenario === "live" ? ", rain on Day 1" : ""})
                                        </button>

                                        {/* Info Message */}
                                        <p className="text-xs text-neutral-500 text-center pt-4">
                                            Powered by AI • Customized with your preferences
                                        </p>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                ) : (
                    <div className="min-h-screen">
                        {/* Hero Banner */}
                        {(
                            <div
                                className="h-80 bg-center bg-cover relative"
                                style={images[0] ? { backgroundImage: `url(${URL.createObjectURL(images[0])})` } : {}}
                            >
                                <div className="absolute inset-0 bg-gradient-to-t from-neutral-950 via-neutral-950/50 to-transparent"></div>
                                <div className="absolute inset-0 flex items-center justify-center">
                                    <div className="text-center">
                                        <h1 className="text-5xl font-bold mb-3 bg-gradient-to-r from-blue-300 via-cyan-300 to-teal-300 bg-clip-text text-transparent">
                                            {destination}
                                        </h1>
                                        <div className="flex items-center justify-center gap-6 text-neutral-300">
                                            <span className="flex items-center gap-2"><Plane size={18} className="text-blue-400" /> {days} Days</span>
                                            <span className="flex items-center gap-2"><Users size={18} className="text-cyan-400" /> {people} People</span>
                                            <span className="flex items-center gap-2"><DollarSign size={18} className="text-green-400" /> {budget || "No limit"}</span>
                                        </div>
                                        {itinerary.vibes?.length > 0 && (
                                            <p className="mt-4 text-neutral-400 text-lg italic">Vibe: {itinerary.vibes.join(", ")}</p>
                                        )}
                                        {itinerary.demo && (
                                            <p className="mt-2 text-xs text-cyan-300/80">Demo trip with sample places</p>
                                        )}
                                    </div>
                                </div>
                            </div>
                        )}

                        {/* Itinerary Content */}
                        <div className="max-w-5xl mx-auto px-6 py-16">
                            {/* Weather changes */}
                            {itinerary.weather && (
                                <div className="mb-12 rounded-xl border border-sky-500/30 bg-sky-500/5 p-6">
                                    <h2 className="text-xl font-bold text-sky-200 mb-1">
                                        {itinerary.weather.changes?.length
                                            ? `Weather changed ${itinerary.weather.changes.length} part${itinerary.weather.changes.length === 1 ? "" : "s"} of your plan`
                                            : "Weather looks fine for your plan"}
                                    </h2>
                                    <p className="text-xs text-neutral-500 mb-3">Weather: {itinerary.weather.source}</p>
                                    {itinerary.weather.changes?.length > 0 && (
                                        <ul className="space-y-2 text-sm text-neutral-300">
                                            {itinerary.weather.changes.map((c, i) => (
                                                <li key={i} className="flex gap-2">
                                                    <span>{c.type === "warning" ? "⚠️" : c.type === "replaced" ? "🔁" : "↪️"}</span>
                                                    <span>{c.message}</span>
                                                </li>
                                            ))}
                                        </ul>
                                    )}
                                </div>
                            )}

                            {/* Map Display */}
                            <div className="mb-12">
                                <h2 className="text-2xl font-bold text-neutral-100 mb-6 flex items-center gap-2">
                                    <MapPin size={24} className="text-blue-400" />
                                    Your Journey Map
                                </h2>
                                <ItineraryMap itinerary={itinerary} />
                            </div>

                            {/* Itinerary Details */}
                            {Object.entries(itinerary.itinerary).map(([day, places]) => (
                                <div key={day} className="mb-12">
                                    {/* Day Header */}
                                    <div className="flex items-center gap-4 mb-8">
                                        <div className="flex items-center justify-center w-12 h-12 rounded-lg bg-gradient-to-br from-blue-500 to-cyan-500">
                                            <span className="text-white font-bold text-lg">{day.match(/\d+/)?.[0] || day}</span>
                                        </div>
                                        <h2 className="text-3xl font-bold text-neutral-100">{day}</h2>
                                        {itinerary.weather?.days?.[day] && (
                                            <span className={`ml-auto text-sm px-3 py-1 rounded-full ${itinerary.weather.days[day].is_bad ? "bg-sky-500/20 text-sky-200" : "bg-amber-500/15 text-amber-200"}`}>
                                                {itinerary.weather.days[day].is_bad ? "🌧️" : "☀️"} {itinerary.weather.days[day].description}
                                            </span>
                                        )}
                                    </div>

                                    {/* Places Grid */}
                                    <div className="space-y-4">
                                        {places.map((place, idx) => (
                                            <div
                                                key={idx}
                                                className="group bg-gradient-to-br from-neutral-800/50 to-neutral-900/50 border border-neutral-700/50 rounded-xl p-6 hover:border-blue-500/50 transition-all duration-300 hover:shadow-lg hover:shadow-blue-500/10"
                                            >
                                                <div className="flex items-start justify-between gap-4">
                                                    <div className="flex-1">
                                                        {/* Place Name */}
                                                        <h3 className="text-lg font-semibold text-neutral-100 mb-3 group-hover:text-blue-300 transition-colors">
                                                            {place.name}
                                                        </h3>

                                                        {/* Place Details */}
                                                        <div className="flex flex-wrap gap-4 text-sm text-neutral-400">
                                                            {place.arrival_time && (
                                                                <div className="flex items-center gap-2">
                                                                    <div className="w-2 h-2 rounded-full bg-blue-400"></div>
                                                                    <span>{place.arrival_time}</span>
                                                                </div>
                                                            )}
                                                            {place.estimated_cost && (
                                                                <div className="flex items-center gap-2">
                                                                    <div className="w-2 h-2 rounded-full bg-green-400"></div>
                                                                    <span>{place.estimated_cost}</span>
                                                                </div>
                                                            )}
                                                            {place.visit_duration_min && (
                                                                <div className="flex items-center gap-2">
                                                                    <div className="w-2 h-2 rounded-full bg-cyan-400"></div>
                                                                    <span>~{place.visit_duration_min} min</span>
                                                                </div>
                                                            )}
                                                            {place.weather?.description && (
                                                                <div className="flex items-center gap-2">
                                                                    <span>{place.weather.is_bad ? "🌧️" : "☀️"}</span>
                                                                    <span>{place.weather.description}{place.weather.temperature != null ? `, ${Math.round(place.weather.temperature)}°C` : ""}</span>
                                                                </div>
                                                            )}
                                                            {place.time_spent && (
                                                                <div className="flex items-center gap-2">
                                                                    <div className="w-2 h-2 rounded-full bg-cyan-400"></div>
                                                                    <span>{place.time_spent}</span>
                                                                </div>
                                                            )}
                                                        </div>

                                                        {/* Description */}
                                                        {(place.description || place.tags?.description) && (
                                                            <p className="mt-3 text-neutral-400 text-sm leading-relaxed">
                                                                {place.description || place.tags?.description}
                                                            </p>
                                                        )}

                                                        {/* Weather reroute notes */}
                                                        {place.move_reason && (
                                                            <p className="mt-3 inline-block text-xs px-2.5 py-1 rounded-md bg-sky-500/15 text-sky-200">↪️ {place.move_reason}</p>
                                                        )}
                                                        {place.swap_reason && (
                                                            <p className="mt-3 inline-block text-xs px-2.5 py-1 rounded-md bg-sky-500/15 text-sky-200">🔁 {place.swap_reason}</p>
                                                        )}
                                                        {place.weather_warning && (
                                                            <p className="mt-3 inline-block text-xs px-2.5 py-1 rounded-md bg-amber-500/15 text-amber-200">⚠️ {place.weather_warning}</p>
                                                        )}
                                                    </div>

                                                    {/* Report Button */}
                                                    <div className="flex-shrink-0 flex gap-2">
                                                        {/* View Hotels Button */}
                                                        {place.lat && place.lon && (
                                                            <button
                                                                onClick={() => handleViewHotels(place.name, place.lat, place.lon)}
                                                                className="flex-shrink-0 p-2.5 text-neutral-500 hover:text-purple-400 hover:bg-purple-500/10 rounded-lg transition-all duration-200"
                                                                title="View Hotels"
                                                            >
                                                                <Hotel size={18} />
                                                            </button>
                                                        )}

                                                        {/* Report Button */}
                                                        <button
                                                            onClick={() => handleReportIssue(place.name)}
                                                            className="flex-shrink-0 p-2.5 text-neutral-500 hover:text-orange-400 hover:bg-orange-500/10 rounded-lg transition-all duration-200"
                                                            title="Report Issue"
                                                        >
                                                            <AlertTriangle size={18} />
                                                        </button>
                                                    </div>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            ))}

                            {/* Action Buttons */}
                            <div className="flex gap-4 justify-center mt-16 pt-8 border-t border-neutral-700/50">
                                <button
                                    onClick={handleSaveItinerary}
                                    className="px-8 py-3.5 bg-gradient-to-r from-blue-500 to-cyan-500 hover:from-blue-600 hover:to-cyan-600 text-white rounded-xl font-semibold flex items-center gap-2 transition-all duration-300 hover:shadow-lg hover:shadow-blue-500/20"
                                >
                                    <Save size={18} />
                                    Save Itinerary
                                </button>
                                <button
                                    onClick={() => setItinerary(null)}
                                    className="px-8 py-3.5 bg-neutral-800 hover:bg-neutral-700 text-neutral-100 rounded-xl font-semibold transition-all duration-300"
                                >
                                    Edit Plan
                                </button>
                            </div>
                        </div>
                    </div>
                )}
                {/* REPORT ISSUE MODAL */}
                {reportingPlace && (
                    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4 backdrop-blur-sm">
                        <div className="bg-gradient-to-br from-neutral-800 to-neutral-900 border border-neutral-700/50 p-8 rounded-2xl w-full max-w-sm shadow-2xl">
                            <div className="flex justify-between items-start mb-6">
                                <div>
                                    <h3 className="text-2xl font-bold text-neutral-100">Report Issue</h3>
                                    <p className="text-neutral-500 text-sm mt-1">Help us improve this location</p>
                                </div>
                                <button
                                    onClick={() => setReportingPlace(null)}
                                    className="text-neutral-400 hover:text-neutral-300 transition-colors p-1"
                                >
                                    <X size={24} />
                                </button>
                            </div>

                            <p className="text-neutral-400 mb-6 text-sm">
                                What's the issue at <span className="text-blue-300 font-semibold">{reportingPlace}</span>?
                            </p>

                            <div className="grid grid-cols-2 gap-3">
                                {[
                                    { label: "🌧️ Weather", value: "Rain / Weather" },
                                    { label: "⛔ Closed", value: "Closed" },
                                    { label: "👥 Too Crowded", value: "Too Crowded" },
                                    { label: "⏰ Running Late", value: "Running Late" },
                                    { label: "👎 Don't Like", value: "Don't like it" },
                                    { label: "💰 Expensive", value: "Too Expensive" },
                                ].map(issue => (
                                    <button
                                        key={issue.value}
                                        onClick={() => submitIssue(issue.value)}
                                        disabled={loadingAlternatives}
                                        className="p-4 bg-neutral-700/30 hover:bg-neutral-600/50 border border-neutral-600/50 hover:border-blue-400/50 rounded-xl text-sm font-medium transition-all duration-200 text-neutral-300 hover:text-blue-300 text-center disabled:opacity-50 disabled:cursor-not-allowed"
                                    >
                                        {loadingAlternatives ? <Loader2 className="inline animate-spin" size={16} /> : issue.label}
                                    </button>
                                ))}
                            </div>
                        </div>
                    </div>
                )}

                {/* ALTERNATIVES DISPLAY MODAL */}
                {showingAlternatives && alternatives[showingAlternatives] && (
                    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4 backdrop-blur-sm">
                        <div className="bg-gradient-to-br from-neutral-800 to-neutral-900 border border-neutral-700/50 p-8 rounded-2xl w-full max-w-lg shadow-2xl">
                            <div className="flex justify-between items-start mb-6">
                                <div>
                                    <h3 className="text-2xl font-bold text-neutral-100">✨ Alternative Suggestions</h3>
                                    <p className="text-neutral-500 text-sm mt-1">Here are better options for you</p>
                                </div>
                                <button
                                    onClick={() => setShowingAlternatives(null)}
                                    className="text-neutral-400 hover:text-neutral-300 transition-colors p-1"
                                >
                                    <X size={24} />
                                </button>
                            </div>

                            <p className="text-neutral-400 mb-6 text-sm">
                                Instead of <span className="text-orange-300 font-semibold">{showingAlternatives}</span>, try:
                            </p>

                            <div className="space-y-4">
                                {alternatives[showingAlternatives]?.map((alt, idx) => (
                                    <div key={idx} className="bg-neutral-700/30 border border-neutral-600/50 rounded-xl p-5 hover:border-green-400/50 transition-all duration-200">
                                        <div className="flex items-start justify-between gap-3">
                                            <div className="flex-1">
                                                <h4 className="text-lg font-semibold text-green-300 mb-2">{alt.name}</h4>
                                                <p className="text-neutral-400 text-sm mb-2">{alt.reason}</p>
                                                {alt.estimated_cost && (
                                                    <div className="flex items-center gap-2 text-sm">
                                                        <DollarSign size={14} className="text-green-400" />
                                                        <span className="text-neutral-300">{alt.estimated_cost}</span>
                                                    </div>
                                                )}
                                            </div>
                                            <div className="text-2xl">🎯</div>
                                        </div>
                                    </div>
                                ))}
                            </div>

                            <button
                                onClick={() => setShowingAlternatives(null)}
                                className="w-full mt-6 px-6 py-3 bg-gradient-to-r from-green-500 to-emerald-500 hover:from-green-600 hover:to-emerald-600 text-white rounded-xl font-semibold transition-all duration-300 hover:shadow-lg hover:shadow-green-500/20"
                            >
                                Got it, thanks!
                            </button>
                        </div>
                    </div>
                )}

                {/* HOTELS DISPLAY MODAL */}
                {showingHotels && (loadingHotels || hotels[showingHotels.placeName]) && (
                    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4 backdrop-blur-sm">
                        <div className="bg-gradient-to-br from-neutral-800 to-neutral-900 border border-neutral-700/50 p-8 rounded-2xl w-full max-w-2xl shadow-2xl max-h-[80vh] overflow-y-auto">
                            <div className="flex justify-between items-start mb-6">
                                <div>
                                    <h3 className="text-2xl font-bold text-neutral-100 flex items-center gap-2">
                                        <Hotel size={24} className="text-purple-400" />
                                        Hotels Near {showingHotels.placeName}
                                    </h3>
                                    <p className="text-neutral-500 text-sm mt-1">Browse accommodation options</p>
                                </div>
                                <button
                                    onClick={() => setShowingHotels(null)}
                                    className="text-neutral-400 hover:text-neutral-300 transition-colors p-1"
                                >
                                    <X size={24} />
                                </button>
                            </div>

                            <div className="space-y-4">
                                {loadingHotels ? (
                                    <div className="flex items-center justify-center py-8">
                                        <Loader2 size={24} className="text-purple-400 animate-spin" />
                                        <span className="ml-3 text-neutral-400">Loading hotels...</span>
                                    </div>
                                ) : hotels[showingHotels.placeName]?.length > 0 ? (
                                    hotels[showingHotels.placeName].map((hotel, idx) => (
                                        <div key={idx} className="bg-neutral-700/30 border border-neutral-600/50 rounded-xl p-5 hover:border-purple-400/50 transition-all duration-200">
                                            <div className="flex items-start justify-between gap-3">
                                                <div className="flex-1">
                                                    <div className="flex items-center gap-2 mb-2">
                                                        <h4 className="text-lg font-semibold text-purple-300">{hotel.name}</h4>
                                                        {hotel.rating && (
                                                            <span className="text-xs bg-yellow-500/20 text-yellow-300 px-2 py-1 rounded">⭐ {hotel.rating}</span>
                                                        )}
                                                        {hotel.type && (
                                                            <span className="text-xs bg-blue-500/20 text-blue-300 px-2 py-1 rounded capitalize">
                                                                {hotel.type.replace('_', ' ')}
                                                            </span>
                                                        )}
                                                    </div>
                                                    
                                                    {hotel.description && (
                                                        <p className="text-neutral-400 text-sm mb-3">{hotel.description}</p>
                                                    )}
                                                    
                                                    {/* Price */}
                                                    {hotel.estimated_price_per_night && (
                                                        <div className="flex items-center gap-2 text-sm mb-3">
                                                            <DollarSign size={14} className="text-green-400" />
                                                            <span className="text-neutral-300 font-semibold">{hotel.estimated_price_per_night}/night</span>
                                                        </div>
                                                    )}
                                                    
                                                    {/* Amenities */}
                                                    {hotel.amenities && hotel.amenities.length > 0 && (
                                                        <div className="flex flex-wrap gap-2">
                                                            {hotel.amenities.map((amenity, amenity_idx) => (
                                                                <span key={amenity_idx} className="text-xs bg-neutral-600/50 text-neutral-300 px-2.5 py-1 rounded-full">
                                                                    ✓ {amenity}
                                                                </span>
                                                            ))}
                                                        </div>
                                                    )}

                                                    {/* Contact info if available */}
                                                    {(hotel.website || hotel.phone) && (
                                                        <div className="mt-3 pt-3 border-t border-neutral-600/30 text-xs text-neutral-400 space-y-1">
                                                            {hotel.website && (
                                                                <p>🌐 Website: <span className="text-blue-300">{hotel.website}</span></p>
                                                            )}
                                                            {hotel.phone && (
                                                                <p>📞 Phone: <span className="text-blue-300">{hotel.phone}</span></p>
                                                            )}
                                                        </div>
                                                    )}
                                                </div>
                                                <div className="text-2xl">🏨</div>
                                            </div>
                                        </div>
                                    ))
                                ) : (
                                    <div className="text-center py-8 text-neutral-400">
                                        <p>No hotels found for this location</p>
                                    </div>
                                )}
                            </div>

                            <button
                                onClick={() => setShowingHotels(null)}
                                className="w-full mt-6 px-6 py-3 bg-gradient-to-r from-purple-500 to-indigo-500 hover:from-purple-600 hover:to-indigo-600 text-white rounded-xl font-semibold transition-all duration-300 hover:shadow-lg hover:shadow-purple-500/20"
                            >
                                Close
                            </button>
                        </div>
                    </div>
                )}
            </main>
        </div>
    );
}

export default App;