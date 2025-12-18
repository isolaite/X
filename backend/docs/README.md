# XADXAI Backend Documentation

This directory contains all documentation for the XADXAI backend system.

## Quick Start

1. **Initial Setup**: See [QUICK_START.md](QUICK_START.md)
2. **Database Setup**: See [DATABASE_SETUP.md](DATABASE_SETUP.md)
3. **Environment Configuration**: See [CREATE_ENV.md](CREATE_ENV.md)
4. **Start Application**: See [STARTUP_GUIDE.md](STARTUP_GUIDE.md) ⭐ **Start here to run the app**

## Core Documentation

### Setup & Installation
- [QUICK_START.md](QUICK_START.md) - Quick start guide
- [SETUP_INSTRUCTIONS.md](SETUP_INSTRUCTIONS.md) - Detailed setup instructions
- [CREATE_ENV.md](CREATE_ENV.md) - Environment variable configuration
- [INSTALL_DEPENDENCIES.md](INSTALL_DEPENDENCIES.md) - Python dependencies
- [INSTALL_POSTGRES.md](INSTALL_POSTGRES.md) - PostgreSQL installation
- [POSTGRESQL_SETUP.md](POSTGRESQL_SETUP.md) - PostgreSQL configuration

### Database
- [DATABASE_SETUP.md](DATABASE_SETUP.md) - Database setup guide
- [AUTHENTICATION_SETUP.md](AUTHENTICATION_SETUP.md) - User authentication setup

### Performance & Scaling
- [PGBOUNCER_SETUP.md](PGBOUNCER_SETUP.md) - PgBouncer connection pooling
- [PGBOUNCER_SETUP_COMPLETE.md](PGBOUNCER_SETUP_COMPLETE.md) - PgBouncer setup status
- [OPTIMIZATION_SUMMARY.md](OPTIMIZATION_SUMMARY.md) - Performance optimizations

### Features
- [MULTI_USER_SETUP_COMPLETE.md](MULTI_USER_SETUP_COMPLETE.md) - Multi-user account system
- [EMAIL_SETUP.md](EMAIL_SETUP.md) - Email service configuration
- [ARCHITECTURE_EXPLANATION.md](ARCHITECTURE_EXPLANATION.md) - System architecture

## Scripts

Utility scripts are located in the `scripts/` directory:
- `run_setup.ps1` - Automated setup script
- `setup_database.py` - Database initialization
- `run_migration.py` - Run database migrations
- `install_pgbouncer.ps1` - PgBouncer installation helper
- `start_pgbouncer.ps1` - Start PgBouncer service

## Project Structure

```
backend/
├── docs/                    # All documentation (this directory)
├── scripts/                  # Utility scripts
├── migrations/              # Database migration files
│   ├── schema.sql          # Main database schema
│   ├── add_users_table.sql # Users table migration
│   └── add_user_features.sql # Multi-user features migration
├── app.py                   # Main FastAPI application
├── db_auth.py              # Authentication functions
├── db_pool.py              # Database connection pooling
├── broker_cache.py         # Broker connection caching
├── email_service.py       # Email sending service
├── bot_bridge.py          # Bot management bridge
├── bot_runner.py          # Bot execution logic
└── requirements.txt       # Python dependencies
```

## Key Features

- **Multi-User Support**: User registration, email verification, 2FA
- **Connection Pooling**: Database and broker connection optimization
- **Scalability**: Supports 100,000+ accounts with PgBouncer
- **Security**: Password hashing, email verification, optional 2FA
- **Performance**: Caching, pooling, optimized queries

## Support

For issues or questions, refer to the relevant documentation file or check the code comments.

