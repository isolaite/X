-- News Storage for Multi-User Support
-- Stores personalized news articles per user/trading pair combination

-- News articles table (shared, can be cached per trading pair)
CREATE TABLE IF NOT EXISTS trade_control.news_articles (
    id SERIAL PRIMARY KEY,
    article_url TEXT NOT NULL,
    title TEXT NOT NULL,
    source TEXT,
    published_at TIMESTAMP,
    snippet TEXT,
    image_url TEXT,
    full_text TEXT,
    trading_pairs TEXT[], -- Array of trading pairs this article relates to
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(article_url)
);

-- User news cache (personalized AI summaries per user)
CREATE TABLE IF NOT EXISTS trade_control.user_news_cache (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES trade_control.users(id) ON DELETE CASCADE,
    article_id INTEGER NOT NULL REFERENCES trade_control.news_articles(id) ON DELETE CASCADE,
    ai_summary TEXT NOT NULL,
    trading_pairs TEXT[] NOT NULL, -- User's trading pairs when this was generated
    seen_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, article_id)
);

-- News fetch log (for rate limiting and analytics)
CREATE TABLE IF NOT EXISTS trade_control.news_fetch_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES trade_control.users(id) ON DELETE SET NULL,
    trading_pairs TEXT[] NOT NULL,
    articles_fetched INTEGER DEFAULT 0,
    ai_summaries_generated INTEGER DEFAULT 0,
    fetch_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    success BOOLEAN DEFAULT TRUE,
    error_message TEXT
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_news_articles_trading_pairs ON trade_control.news_articles USING GIN(trading_pairs);
CREATE INDEX IF NOT EXISTS idx_news_articles_published_at ON trade_control.news_articles(published_at DESC);
CREATE INDEX IF NOT EXISTS idx_user_news_cache_user_id ON trade_control.user_news_cache(user_id);
CREATE INDEX IF NOT EXISTS idx_user_news_cache_created_at ON trade_control.user_news_cache(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_news_fetch_log_user_id ON trade_control.news_fetch_log(user_id);
CREATE INDEX IF NOT EXISTS idx_news_fetch_log_fetch_time ON trade_control.news_fetch_log(fetch_time DESC);

-- Function to clean old news articles (older than 7 days)
CREATE OR REPLACE FUNCTION trade_control.cleanup_old_news()
RETURNS void AS $$
BEGIN
    DELETE FROM trade_control.news_articles
    WHERE created_at < NOW() - INTERVAL '7 days'
    AND id NOT IN (SELECT DISTINCT article_id FROM trade_control.user_news_cache);
END;
$$ LANGUAGE plpgsql;

