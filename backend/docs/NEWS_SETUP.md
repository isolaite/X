# News Service Setup Guide

## Overview

The news service fetches real trading news articles and uses AI (Groq/Gemini) to generate trading-focused summaries. It supports:

- **Groq (Llama 3)** - Primary AI service (fast, free tier available)
- **Gemini** - Backup AI service (free tier available)
- **NewsAPI** - Optional for fetching real news articles

## Setup Instructions

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

This will install:
- `groq` - For Groq API (Llama 3)
- `google-generativeai` - For Gemini API
- `newspaper3k` - For article text extraction
- `beautifulsoup4` - For web scraping fallback
- `requests` - For HTTP requests

### 2. Get API Keys

#### Groq API Key (Primary - Recommended)
1. Go to https://console.groq.com
2. Sign up for a free account
3. Create an API key
4. Add to `.env` file: `GROQ_API_KEY=your_groq_key_here`

#### Gemini API Key (Backup)
1. Go to https://aistudio.google.com
2. Sign in with Google account
3. Create an API key
4. Add to `.env` file: `GEMINI_API_KEY=your_gemini_key_here`

#### NewsAPI Key (Optional - for real news fetching)
1. Go to https://newsapi.org
2. Sign up for free tier (100 requests/day)
3. Get API key
4. Add to `.env` file: `NEWSAPI_KEY=your_newsapi_key_here`

### 3. Configure Environment Variables

Add to your `backend/.env` file:

```env
# AI API Keys (Operator/Default)
GROQ_API_KEY=gsk_your_groq_key_here
GEMINI_API_KEY=AIza_your_gemini_key_here

# News API (Optional)
NEWSAPI_KEY=your_newsapi_key_here
```

### 4. User API Keys (Optional)

Users can add their own API keys in Settings → AI News Configuration:
- Their keys take priority over operator keys
- If user keys fail, operator keys are used as fallback
- If all keys fail, mock summaries are generated

## How It Works

1. **News Fetching**: 
   - If NewsAPI key is configured, fetches real articles
   - Otherwise, uses mock article data for testing

2. **Article Processing**:
   - Extracts text from article URLs using `newspaper3k` or `BeautifulSoup`
   - Handles paywalls and anti-bot protections gracefully

3. **AI Analysis**:
   - Tries user's Groq key first
   - Falls back to operator's Groq key
   - Falls back to user's Gemini key
   - Falls back to operator's Gemini key
   - If all fail, generates basic summary

4. **Trading Focus**:
   - AI analyzes articles against user's saved trading pairs
   - Generates concise summaries with:
     - Key price levels (support/resistance)
     - Entry/exit points
     - Risk-reward considerations
     - Market sentiment indicators

## API Endpoint

**POST** `/api/news/fetch`

Request body:
```json
{
  "trading_pairs": ["EURUSD", "GBPUSD", "XAUUSD"],
  "user_groq_key": "optional_user_groq_key",
  "user_gemini_key": "optional_user_gemini_key"
}
```

Response:
```json
[
  {
    "id": "news-0",
    "title": "EUR Market Update",
    "url": "https://...",
    "source": "Financial Times",
    "time": "2 hours ago",
    "symbol": "EURUSD",
    "snippet": "Article description...",
    "image": "https://...",
    "aiSummary": "📊 Trading Insight: EUR shows bullish momentum...",
    "fullText": "Full article text..."
  }
]
```

## Testing

1. Start the backend server
2. Navigate to Home page (Trading News)
3. News widgets should appear
4. If API keys are configured, real AI summaries will be generated
5. If not, mock summaries will be used

## Troubleshooting

- **"Groq library not available"**: Run `pip install groq`
- **"Gemini library not available"**: Run `pip install google-generativeai`
- **"Newspaper library not available"**: Run `pip install newspaper3k`
- **API errors**: Check API keys in `.env` file
- **Rate limits**: Free tiers have limits; consider upgrading or using user keys

