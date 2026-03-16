
import { useState } from 'react'
import { supabase } from '../supabaseClient'
import { useNavigate } from 'react-router-dom'
import { Loader2, Plane, ArrowRight } from 'lucide-react'

export default function Login() {
    const [loading, setLoading] = useState(false)
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [isSignUp, setIsSignUp] = useState(false)
    const navigate = useNavigate()

    const handleAuth = async (e) => {
        e.preventDefault()
        setLoading(true)
        try {
            if (isSignUp) {
                const { error } = await supabase.auth.signUp({
                    email,
                    password,
                })
                if (error) throw error
                alert('Check your email for the login link!')
            } else {
                const { error } = await supabase.auth.signInWithPassword({
                    email,
                    password,
                })
                if (error) throw error
                navigate('/')
            }
        } catch (error) {
            alert(error.error_description || error.message)
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className="min-h-screen bg-gradient-to-br from-neutral-950 via-slate-900 to-neutral-950 flex items-center justify-center p-4 relative overflow-hidden">
            {/* Decorative gradient orbs */}
            <div className="absolute top-0 left-1/4 w-96 h-96 bg-blue-500/10 rounded-full blur-3xl -z-10"></div>
            <div className="absolute bottom-0 right-1/4 w-96 h-96 bg-cyan-500/10 rounded-full blur-3xl -z-10"></div>

            <div className="w-full max-w-md">
                {/* Logo Section */}
                <div className="text-center mb-12">
                    <div className="flex items-center justify-center gap-2 mb-4">
                        <div className="p-3 bg-gradient-to-br from-blue-500/20 to-cyan-500/20 rounded-lg border border-blue-500/30">
                            <Plane className="text-blue-400" size={28} />
                        </div>
                    </div>
                    <h1 className="text-4xl font-bold bg-gradient-to-r from-blue-400 via-cyan-400 to-teal-400 bg-clip-text text-transparent mb-2">
                        TravelEase
                    </h1>
                    <p className="text-neutral-500">AI-Powered Travel Planning</p>
                </div>

                {/* Auth Card */}
                <div className="bg-gradient-to-br from-neutral-800/50 to-neutral-900/50 backdrop-blur-md border border-neutral-700/50 rounded-2xl p-8 shadow-2xl">
                    {/* Welcome Message */}
                    <div className="mb-8">
                        <h2 className="text-2xl font-bold text-neutral-100 mb-2">
                            {isSignUp ? 'Start Your Journey' : 'Welcome Back'}
                        </h2>
                        <p className="text-neutral-500 text-sm">
                            {isSignUp
                                ? 'Create an account to plan amazing trips'
                                : 'Sign in to your account to continue'}
                        </p>
                    </div>

                    {/* Form */}
                    <form onSubmit={handleAuth} className="space-y-5">
                        {/* Email Input */}
                        <div>
                            <label className="block text-sm font-medium text-neutral-300 mb-2">
                                Email Address
                            </label>
                            <input
                                className="w-full bg-neutral-700/30 border border-neutral-600 rounded-xl px-4 py-3 text-neutral-200 placeholder:text-neutral-500 outline-none transition-all duration-300 focus:border-blue-400 focus:bg-neutral-700/50 focus:ring-1 focus:ring-blue-400/20"
                                type="email"
                                placeholder="you@example.com"
                                value={email}
                                required
                                onChange={(e) => setEmail(e.target.value)}
                            />
                        </div>

                        {/* Password Input */}
                        <div>
                            <label className="block text-sm font-medium text-neutral-300 mb-2">
                                Password
                            </label>
                            <input
                                className="w-full bg-neutral-700/30 border border-neutral-600 rounded-xl px-4 py-3 text-neutral-200 placeholder:text-neutral-500 outline-none transition-all duration-300 focus:border-blue-400 focus:bg-neutral-700/50 focus:ring-1 focus:ring-blue-400/20"
                                type="password"
                                placeholder="••••••••"
                                value={password}
                                required
                                onChange={(e) => setPassword(e.target.value)}
                            />
                        </div>

                        {/* Submit Button */}
                        <button
                            type="submit"
                            disabled={loading}
                            className="w-full mt-8 px-6 py-3.5 bg-gradient-to-r from-blue-500 to-cyan-500 hover:from-blue-600 hover:to-cyan-600 text-white font-semibold rounded-xl transition-all duration-300 flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed hover:shadow-lg hover:shadow-blue-500/20"
                        >
                            {loading ? (
                                <>
                                    <Loader2 className="animate-spin" size={18} />
                                    <span>Please wait...</span>
                                </>
                            ) : (
                                <>
                                    <span>{isSignUp ? 'Create Account' : 'Sign In'}</span>
                                    <ArrowRight size={18} />
                                </>
                            )}
                        </button>
                    </form>

                    {/* Toggle Auth Mode */}
                    <div className="mt-8 pt-8 border-t border-neutral-700/50">
                        <p className="text-center text-neutral-400 text-sm">
                            {isSignUp ? 'Already have an account?' : "Don't have an account?"}
                            <button
                                onClick={() => setIsSignUp(!isSignUp)}
                                className="ml-2 text-blue-400 hover:text-blue-300 font-semibold transition-colors"
                            >
                                {isSignUp ? 'Sign In' : 'Sign Up'}
                            </button>
                        </p>
                    </div>
                </div>

                {/* Footer Note */}
                <p className="text-center text-neutral-600 text-xs mt-8">
                    By continuing, you agree to our Terms of Service and Privacy Policy
                </p>
            </div>
        </div>
    )
}
