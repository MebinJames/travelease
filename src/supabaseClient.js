
import { createClient } from '@supabase/supabase-js'

const supabaseUrl = 'https://akjjirzfqhkslbzxymuy.supabase.co'
const supabaseKey = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImFramppcnpmcWhrc2xienh5bXV5Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3Njk1Mzg0MzcsImV4cCI6MjA4NTExNDQzN30.1byeRRLCncWHVkwFmgMVI-Gx4mMfTjaMS52S-mOdEKs'

export const supabase = createClient(supabaseUrl, supabaseKey)
