import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { supabase } from "./supabaseClient";
import { BentoGrid, BentoGridItem } from "./components/BentoGrid";
import { Upload, MapPin, Users, DollarSign, Loader2, Plane, AlertTriangle, X, Save, LogOut } from "lucide-react";
import { motion } from "framer-motion";

function App() {
    const [images, setImages] = useState([]);
    const [destination, setDestination] = useState("");
    const [days, setDays] = useState(3);
    const [budget, setBudget] = useState("");
    const [loading, setLoading] = useState(false);
    const [itinerary, setItinerary] = useState(null);
    const [reportingPlace, setReportingPlace] = useState(null);
    const [alternatives, setAlternatives] = useState({}); // { placeName: [alt1, alt2] }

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
            saved.push({ destination, vibe: itinerary.vibe, days, plan_json: itinerary, timestamp: Date.now() });
            localStorage.setItem('itineraries', JSON.stringify(saved));
            alert("Itinerary saved to localStorage (dev mode)!");
            return;
        }

        try {
            const { error } = await supabase.from('itineraries').insert({
                user_id: user.id,
                destination: destination,
                vibe: itinerary.vibe,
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

    const handleReportIssue = (placeName) => {
        setReportingPlace(placeName);
    };

    const submitIssue = async (issue) => {
        if (!reportingPlace) return;

        const placeName = reportingPlace;
        setReportingPlace(null); // Close modal

        // Optimistic update or loading state could go here

        try {
            const formData = new FormData();
            formData.append("place_name", placeName);
            formData.append("issue", issue);
            formData.append("destination", destination);
            formData.append("vibe", itinerary.vibe);

            const response = await fetch("http://localhost:8000/get_alternatives", {
                method: "POST",
                body: formData
            });
            const data = await response.json();

            setAlternatives(prev => ({
                ...prev,
                [placeName]: data.alternatives
            }));

        } catch (error) {
            console.error("Error fetching alternatives:", error);
            alert("Failed to find alternatives.");
        }
    };

    const handleImageUpload = (e) => {
        setImages([...images, ...e.target.files]);
    };

    const generateItinerary = async () => {
        if (!destination) {
            alert("Please enter a destination");
            return;
        }

        setLoading(true);
        const formData = new FormData();
        images.forEach((image) => {
            formData.append("files", image);
        });
        formData.append("destination", destination);
        formData.append("days", days);
        formData.append("people", people);
        formData.append("budget", budget);

        try {
            const response = await fetch("http://localhost:8000/generate_itinerary", {
                method: "POST",
                body: formData,
            });
            if (!response.ok) {
                const errData = await response.json();
                console.error("Server Error:", errData);
                alert(`Error: ${JSON.stringify(errData)}`);
                return;
            }
            const data = await response.json();
            setItinerary(data);
        } catch (error) {
            console.error("Error generating itinerary:", error);
            alert("Failed to connect to server.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen bg-neutral-950 p-8 text-neutral-200 font-sans">
            <header className="max-w-7xl mx-auto mb-12 flex justify-between items-center">
                <div>
                    <h1 className="text-4xl font-bold bg-gradient-to-r from-teal-400 to-blue-500 bg-clip-text text-transparent">
                        TravelEase
                    </h1>
                    <div className="text-sm text-neutral-500">AI-Powered Group Travel</div>
                </div>
                {user && (
                    <button onClick={handleLogout} className="flex items-center gap-2 text-neutral-400 hover:text-white transition-colors">
                        <LogOut size={16} /> Logout
                    </button>
                )}
            </header>

            <main className="max-w-7xl mx-auto space-y-12">
                {/* INPUT SECTION */}
                <section>
                    <h2 className="text-2xl font-bold mb-6">1. Set the Vibe</h2>
                    <BentoGrid className="max-w-4xl mx-0">
                        {/* Image Upload Tile */}
                        <BentoGridItem
                            title="Upload Vibe Images"
                            description="Upload photos of places you like to set the mood."
                            header={
                                <div className="flex flex-col items-center justify-center h-full min-h-[6rem] rounded-xl bg-neutral-900 border border-neutral-800 border-dashed">
                                    <input
                                        type="file"
                                        multiple
                                        onChange={handleImageUpload}
                                        className="hidden"
                                        id="file-upload"
                                    />
                                    <label
                                        htmlFor="file-upload"
                                        className="cursor-pointer flex flex-col items-center"
                                    >
                                        <Upload className="h-8 w-8 text-neutral-500 mb-2" />
                                        <span className="text-xs text-neutral-400">
                                            Click to upload
                                        </span>
                                    </label>
                                </div>
                            }
                            className="md:col-span-1"
                        />

                        {/* Preview Tiles */}
                        {images.map((img, i) => (
                            <BentoGridItem
                                key={i}
                                title={`Vibe Inspiration #${i + 1}`}
                                description={img.name}
                                header={
                                    <div className="h-full min-h-[6rem] rounded-xl overflow-hidden bg-neutral-900">
                                        <img
                                            src={URL.createObjectURL(img)}
                                            alt="preview"
                                            className="w-full h-full object-cover opacity-70"
                                        />
                                    </div>
                                }
                                className="md:col-span-1"
                            />
                        ))}
                    </BentoGrid>
                </section>

                <section>
                    <h2 className="text-2xl font-bold mb-6">2. Mission Control</h2>
                    <div className="grid grid-cols-1 md:grid-cols-4 gap-4 max-w-5xl">
                        <div className="bg-neutral-900 p-4 rounded-xl border border-neutral-800 flex items-center space-x-3">
                            <MapPin className="text-teal-500 shrink-0" />
                            <input
                                type="text"
                                placeholder="Destination"
                                className="bg-transparent outline-none w-full placeholder:text-neutral-600"
                                value={destination}
                                onChange={(e) => setDestination(e.target.value)}
                            />
                        </div>
                        <div className="bg-neutral-900 p-4 rounded-xl border border-neutral-800 flex items-center space-x-3">
                            <Users className="text-blue-500 shrink-0" />
                            <input
                                type="number"
                                placeholder="People"
                                className="bg-transparent outline-none w-full placeholder:text-neutral-600"
                                value={people}
                                onChange={(e) => setPeople(parseInt(e.target.value) || 1)}
                            />
                        </div>
                        <div className="bg-neutral-900 p-4 rounded-xl border border-neutral-800 flex items-center space-x-3">
                            <div className="text-purple-500 font-bold shrink-0">Days</div>
                            <input
                                type="number"
                                placeholder="Days"
                                className="bg-transparent outline-none w-full placeholder:text-neutral-600"
                                value={days}
                                onChange={(e) => setDays(parseInt(e.target.value) || 1)}
                            />
                        </div>
                        <div className="bg-neutral-900 p-4 rounded-xl border border-neutral-800 flex items-center space-x-3">
                            <DollarSign className="text-green-500 shrink-0" />
                            <input
                                type="text"
                                placeholder="Budget"
                                className="bg-transparent outline-none w-full placeholder:text-neutral-600"
                                value={budget}
                                onChange={(e) => setBudget(e.target.value)}
                            />
                        </div>
                    </div>

                    <button
                        onClick={generateItinerary}
                        disabled={loading}
                        className="mt-6 px-8 py-3 bg-teal-600 rounded-full font-bold hover:bg-teal-500 transition-colors flex items-center space-x-2 disabled:opacity-50"
                    >
                        {loading ? <Loader2 className="animate-spin" /> : <Plane />}
                        <span>Generate Itinerary</span>
                    </button>
                </section>

                {/* RESULTS SECTION */}
                {itinerary && (
                    <section>
                        <div className="flex justify-between items-center mb-6">
                            <h2 className="text-2xl font-bold">3. The Plan - {itinerary.vibe} Vibes</h2>
                            <button
                                onClick={handleSaveItinerary}
                                className="flex items-center gap-2 px-4 py-2 bg-neutral-800 hover:bg-neutral-700 rounded-lg text-sm font-semibold transition-colors border border-neutral-700"
                            >
                                <Save size={16} /> Save Plan
                            </button>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                            {Object.entries(itinerary.itinerary).map(([day, places]) => (
                                <div key={day} className="bg-neutral-900 border border-neutral-800 rounded-xl p-6">
                                    <h3 className="text-xl font-bold text-teal-400 mb-4">{day}</h3>
                                    <div className="space-y-4">
                                        {places.map((place, idx) => (
                                            <div key={idx} className="flex flex-col space-y-2">
                                                <div className="flex items-start space-x-3">
                                                    <div className="w-2 h-2 mt-2 rounded-full bg-neutral-600 shrink-0" />
                                                    <div className="flex-1">
                                                        <div className="font-semibold flex items-center justify-between">
                                                            <div className="flex items-center gap-2">
                                                                {place.arrival_time && (
                                                                    <span className="text-xs font-mono text-purple-400 bg-purple-900/30 px-1 rounded">
                                                                        {place.arrival_time}
                                                                    </span>
                                                                )}
                                                                {place.name}
                                                                {place.estimated_cost && (
                                                                    <span className="text-[10px] bg-green-900 text-green-300 px-1.5 py-0.5 rounded border border-green-800">
                                                                        {place.estimated_cost}
                                                                    </span>
                                                                )}
                                                            </div>
                                                            <button
                                                                onClick={() => handleReportIssue(place.name)}
                                                                className="text-neutral-500 hover:text-red-400 transition-colors p-1"
                                                                title="Report Issue"
                                                            >
                                                                <AlertTriangle size={14} />
                                                            </button>
                                                        </div>
                                                        <div className="text-xs text-neutral-500">
                                                            {Object.entries(place.tags)
                                                                .slice(0, 3)
                                                                .map(([k, v]) => `${k}=${v}`)
                                                                .join(", ")}
                                                        </div>
                                                    </div>
                                                </div>

                                                {/* Alternatives Display */}
                                                {alternatives[place.name] && (
                                                    <div className="ml-5 p-3 bg-neutral-800 rounded-lg space-y-2 border border-neutral-700">
                                                        <div className="text-xs font-bold text-teal-400">Suggested Alternatives:</div>
                                                        {alternatives[place.name].map((alt, i) => (
                                                            <div key={i} className="text-xs flex justify-between">
                                                                <span>{alt.name} <span className="text-neutral-500">({alt.reason})</span></span>
                                                                {alt.estimated_cost && <span className="text-green-400">{alt.estimated_cost}</span>}
                                                            </div>
                                                        ))}
                                                    </div>
                                                )}
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            ))}
                        </div>
                    </section>
                )}
                {/* REPORT ISSUE MODAL */}
                {reportingPlace && (
                    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4 backdrop-blur-sm">
                        <div className="bg-neutral-900 border border-neutral-800 p-6 rounded-2xl w-full max-w-sm shadow-2xl">
                            <div className="flex justify-between items-center mb-4">
                                <h3 className="text-xl font-bold">Report Issue</h3>
                                <button onClick={() => setReportingPlace(null)}><X size={20} /></button>
                            </div>
                            <p className="text-sm text-neutral-400 mb-4">
                                What's wrong at <span className="text-white font-semibold">{reportingPlace}</span>?
                            </p>
                            <div className="grid grid-cols-2 gap-3">
                                {["Rain / Weather", "Closed", "Too Crowded", "Running Late", "Don't like it", "Too Expensive"].map(issue => (
                                    <button
                                        key={issue}
                                        onClick={() => submitIssue(issue)}
                                        className="p-3 bg-neutral-800 hover:bg-neutral-700 rounded-xl text-sm font-medium transition-colors text-left"
                                    >
                                        {issue}
                                    </button>
                                ))}
                            </div>
                        </div>
                    </div>
                )}
            </main>
        </div>
    );
}

export default App;