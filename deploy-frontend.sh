#!/bin/bash
set -e

echo "================================================="
echo "   LeadMap Frontend Deployment (Vercel)          "
echo "================================================="

# Check if Vercel CLI is installed
if ! command -v vercel &> /dev/null; then
    echo "Vercel CLI not found. Installing via npm..."
    npm install -g vercel
fi

# Check if user is logged into Vercel
if ! vercel whoami &> /dev/null; then
    echo "You are not logged into Vercel."
    echo "Please run 'vercel login' first, then re-run this script."
    exit 1
fi

cd frontend

echo "Running Vercel production deployment..."
# The --prod flag pushes straight to production
vercel --prod

echo ""
echo "================================================="
echo "✅ Deployment successful! (or check the link above)"
echo "================================================="
echo "IMPORTANT NEXT STEPS:"
echo "1. Go to your Vercel Dashboard for this new project."
echo "2. Navigate to Settings -> Environment Variables."
echo "3. Add the following variables:"
echo "   - SUPABASE_URL (e.g., https://cccsvrfqlnapjifnaykp.supabase.co)"
echo "   - SUPABASE_ANON_KEY"
echo "   - API_BASE_URL (Your Railway deployment URL)"
echo ""
echo "4. IMPORTANT: Once you have your Vercel production URL,"
echo "   go to your Railway dashboard and add it to CORS_ORIGINS."
echo "================================================="
