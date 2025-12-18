# LockBot Sandbox Test Plan

**Purpose:** Comprehensive end-to-end testing of LockBot functionality in TrueLayer sandbox environment before production deployment.

**Last Updated:** 2024

---

## Prerequisites

- TrueLayer sandbox account configured
- Local development environment running
- PostgreSQL database accessible
- Environment variables configured (`.env` file)
- Backend API server running
- Frontend application accessible

---

## Quick-Start: Run These Steps Today

**Use this condensed checklist to quickly validate core functionality before implementing new features.**

### Step 1: Configure & Connect (5 minutes)
1. Verify `.env` has:
   ```bash
   TL_CLIENT_ID=your_sandbox_client_id
   TL_CLIENT_SECRET=your_sandbox_client_secret
   TL_ENV=sandbox
   TL_REDIRECT_URI=http://localhost:8000/auth/callback
   ```

2. Start backend: `uvicorn backend.app:app --reload --port 8000`

3. Connect bank:
   - Open: `http://localhost:8000/auth/start?user_id=1`
   - Complete TrueLayer sandbox consent
   - Verify redirect to `/auth/callback` succeeds

4. Verify tokens stored:
   ```sql
   SELECT user_id, account_id, expires_at FROM bank_connections WHERE user_id = 1;
   ```

### Step 2: Detect Income & Create Lock (5 minutes)
1. Pull transactions and detect income:
   ```bash
   # Your endpoint to fetch and process transactions
   curl -X POST http://localhost:8000/api/income/detect?user_id=1 \
     -H "Authorization: Bearer YOUR_JWT_TOKEN"
   ```

2. Verify income detected:
   ```sql
   SELECT transaction_id, amount, description, is_income 
   FROM transactions 
   WHERE user_id = 1 AND is_income = true;
   ```

3. Create lock rule:
   ```bash
   curl -X POST http://localhost:8000/api/locks/rules \
     -H "Authorization: Bearer YOUR_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "user_id": 1,
       "lock_type": "percentage",
       "lock_percentage": 30,
       "lock_period_days": 30,
       "target_account_id": "bills_account_id"
     }'
   ```

4. Process lock:
   ```bash
   curl -X POST http://localhost:8000/api/locks/process?user_id=1 \
     -H "Authorization: Bearer YOUR_JWT_TOKEN"
   ```

5. Verify lock created:
   ```sql
   SELECT lock_id, locked_amount, status FROM locks WHERE user_id = 1;
   ```

### Step 3: Create & Process Bills (5 minutes)
1. Create 2-3 test bills:
   ```bash
   curl -X POST http://localhost:8000/api/bills \
     -H "Authorization: Bearer YOUR_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "user_id": 1,
       "bill_name": "Rent",
       "amount": 500.00,
       "due_date": "2024-02-01",
       "recipient_account_id": "test_recipient_id"
     }'
   ```

2. Set due dates to today (for testing):
   ```sql
   UPDATE bills SET due_date = CURRENT_DATE WHERE user_id = 1 AND status = 'pending';
   ```

3. Process today's bills:
   ```bash
   curl -X POST http://localhost:8000/api/bills/process-today \
     -H "Authorization: Bearer YOUR_JWT_TOKEN"
   ```

4. Verify bills processed:
   ```sql
   SELECT bill_id, bill_name, amount, status, payment_id 
   FROM bills 
   WHERE user_id = 1;
   
   SELECT payment_id, status, amount 
   FROM payments 
   WHERE user_id = 1;
   ```

### Step 4: Test Edge Cases (5 minutes)
1. Test insufficient funds:
   - Create bill with amount > locked balance
   - Process bills
   - Verify payment NOT initiated, bill status = "failed"

2. Verify error handling:
   ```sql
   SELECT bill_id, status, error_message 
   FROM bills 
   WHERE status = 'failed';
   ```

**Expected Result:** All core flows work end-to-end. If any step fails, refer to the detailed sections below for troubleshooting.

---

## 1. Core Sandbox Configuration

### 1.1 TrueLayer Sandbox App Setup

**Objective:** Verify sandbox application is correctly configured in TrueLayer dashboard.

**Steps:**
1. Log into TrueLayer Developer Portal
2. Navigate to your sandbox application
3. Verify the following settings:

**Checklist:**
- [ ] **Redirect URI** is set to: `http://localhost:PORT/auth/callback` (or your local callback URL)
  - Example: `http://localhost:8000/auth/callback`
  - Must match exactly (including protocol, port, and path)
- [ ] **Client ID** is present and copied to `.env` file
- [ ] **Client Secret** is present and copied to `.env` file
- [ ] **Environment** is set to "Sandbox" (not Production)
- [ ] **Scopes** are configured correctly:
  - `accounts`
  - `transactions`
  - `balance`
  - `offline_access` (for refresh tokens)

**Verification:**
```bash
# Check .env file contains:
TL_CLIENT_ID=your_sandbox_client_id
TL_CLIENT_SECRET=your_sandbox_client_secret
TL_ENV=sandbox
TL_REDIRECT_URI=http://localhost:8000/auth/callback
```

**Expected Result:** All configuration values are present and match TrueLayer dashboard.

---

### 1.2 Local Environment Verification

**Objective:** Ensure local API can reach TrueLayer sandbox and OAuth flow is accessible.

**Steps:**
1. Start your backend API server:
   ```bash
   # Example command (adjust for your setup)
   python backend/app.py
   # or
   uvicorn backend.app:app --reload --port 8000
   ```

2. Verify API is running:
   ```bash
   curl http://localhost:8000/health
   # Should return 200 OK
   ```

3. Test OAuth start endpoint:
   - Open browser to: `http://localhost:8000/auth/start?user_id=1`
   - Or use your frontend "Connect bank" button/link

**Checklist:**
- [ ] Backend API starts without errors
- [ ] Health check endpoint returns success
- [ ] OAuth start URL is accessible in browser
- [ ] Clicking "Connect bank" redirects to TrueLayer sandbox consent screen
- [ ] TrueLayer consent screen displays (not production login)

**Expected Result:** 
- Browser redirects to TrueLayer sandbox consent page
- URL should contain `sandbox.truelayer.com` or similar sandbox domain
- Consent screen shows test bank options

**Common Issues:**
- **Port mismatch:** Ensure redirect URI in TrueLayer matches your local port
- **HTTPS required:** Some TrueLayer configs require HTTPS; use `https://localhost:8000` or ngrok
- **CORS errors:** Ensure frontend CORS settings allow localhost origins

---

## 2. Connect Sandbox Bank and Store Tokens

### 2.1 Initiate Bank Connection Flow

**Objective:** Complete OAuth flow and connect a test bank account.

**Steps:**
1. Start connection from frontend:
   - Click "Connect bank" button
   - Or navigate directly to: `/auth/start?user_id=1`

2. In TrueLayer sandbox consent screen:
   - Select a test bank (e.g., "Sandbox Monzo" or "Generic UK Bank")
   - Complete the consent flow
   - Approve requested permissions

3. Verify redirect back to callback:
   - Should redirect to: `http://localhost:8000/auth/callback?code=AUTH_CODE&state=STATE`
   - Check browser console for errors

**Checklist:**
- [ ] OAuth flow initiates successfully
- [ ] Sandbox bank selection appears
- [ ] Consent is granted
- [ ] Redirect to callback URL occurs
- [ ] No errors in browser console
- [ ] No errors in backend logs

**Expected Result:** User is redirected back to your application after consent.

---

### 2.2 Token Storage Verification

**Objective:** Verify access and refresh tokens are stored correctly in database.

**Steps:**
1. After successful callback, check database:

```sql
-- Check tokens table (adjust table name to match your schema)
SELECT 
    user_id,
    account_id,
    access_token_hash,  -- or access_token if not hashed
    refresh_token_hash, -- or refresh_token if not hashed
    expires_at,
    created_at
FROM bank_connections
WHERE user_id = 1
ORDER BY created_at DESC
LIMIT 1;
```

2. Verify token fields:
   - `access_token` is present (or hash if encrypted)
   - `refresh_token` is present (or hash if encrypted)
   - `expires_at` is set to future timestamp
   - `account_id` matches TrueLayer account identifier

**Checklist:**
- [ ] Access token is stored in database
- [ ] Refresh token is stored in database
- [ ] Token expiration timestamp is set
- [ ] Account ID (TrueLayer account identifier) is stored
- [ ] User ID is correctly associated
- [ ] Created timestamp is set

**Expected Result:** All token data is persisted correctly.

---

### 2.3 Bank Account Details Storage

**Objective:** Verify bank account identifiers and details are stored.

**Steps:**
1. After connection, check account details table:

```sql
-- Check accounts table
SELECT 
    account_id,
    user_id,
    provider_account_id,  -- TrueLayer account ID
    account_type,
    account_number,
    sort_code,
    account_name,
    currency,
    created_at
FROM bank_accounts
WHERE user_id = 1
ORDER BY created_at DESC;
```

2. Verify account information matches TrueLayer response:
   - Account ID (TrueLayer identifier)
   - Sort code (if UK bank)
   - Account number (masked or full, depending on permissions)
   - Account name/type
   - Currency

**Checklist:**
- [ ] Account ID (TrueLayer identifier) is stored
- [ ] Sort code is stored (for UK banks)
- [ ] Account number is stored (may be masked)
- [ ] Account name/type is stored
- [ ] Currency is stored
- [ ] All fields match TrueLayer API response

**Expected Result:** Complete account details are stored in database.

---

### 2.4 List Connections/Accounts Endpoint

**Objective:** Verify API endpoint returns connected account details correctly.

**Steps:**
1. Call your list accounts endpoint:
   ```bash
   # Example (adjust endpoint to match your API)
   curl -X GET http://localhost:8000/me/accounts \
     -H "Authorization: Bearer YOUR_JWT_TOKEN"
   ```

2. Or use frontend:
   - Navigate to "My Accounts" or "Connected Banks" page
   - Verify account appears in list

**Checklist:**
- [ ] API endpoint returns 200 OK
- [ ] Response includes connected account
- [ ] Account details match database records
- [ ] Account ID, sort code, account number are present
- [ ] Frontend displays account correctly
- [ ] No sensitive data (full tokens) is exposed in response

**Expected Response Example:**
```json
{
  "accounts": [
    {
      "account_id": "acc_123456",
      "account_name": "Current Account",
      "account_number": "****1234",
      "sort_code": "12-34-56",
      "currency": "GBP",
      "provider": "truelayer",
      "connected_at": "2024-01-15T10:30:00Z"
    }
  ]
}
```

**Expected Result:** API and frontend correctly display connected account information.

---

## 3. Simulate Income and Locking

### 3.1 Income Detection

**Objective:** Test income detection logic and mark incoming transactions as salary/income.

**Note:** TrueLayer's sandbox banks come with built-in test transaction data. You cannot create arbitrary transactions via their API. Instead, pull existing transactions from the sandbox and identify salary/income transactions based on their descriptions.

**Steps:**
1. **Pull Recent Transactions from Sandbox**
   ```bash
   # Fetch transactions from TrueLayer sandbox
   curl -X GET https://api.truelayer-sandbox.com/v1/accounts/{account_id}/transactions \
     -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
   ```

2. **Identify Salary Transactions:**
   - Review the transaction list returned by TrueLayer
   - Sandbox banks typically include test transactions with descriptions like "SALARY", "PAYROLL", etc.
   - Your income detection logic should identify these based on:
     - Description contains "SALARY" or similar keywords
     - Transaction type is "credit"
     - Amount is above a threshold (e.g., > £1000)
     - Merchant name matches employer patterns

3. Trigger income detection:
   - Call your income detection endpoint: `/api/income/detect?user_id=1`
   - Or wait for scheduled job to run
   - Or manually trigger via admin panel

4. Verify income is detected:
   ```sql
   SELECT 
       transaction_id,
       user_id,
       amount,
       description,
       transaction_type,
       is_income,
       income_category,
       detected_at
   FROM transactions
   WHERE user_id = 1 
     AND is_income = true
   ORDER BY detected_at DESC;
   ```

**Checklist:**
- [ ] Transaction is fetched from TrueLayer
- [ ] Income detection logic identifies salary/income
- [ ] Transaction is marked as `is_income = true`
- [ ] Income category is set (e.g., "salary", "income")
- [ ] Detection timestamp is recorded
- [ ] Amount matches transaction amount

**Expected Result:** Incoming salary transaction is correctly identified and marked as income.

---

### 3.2 Create Lock Rule

**Objective:** Create a lock rule for the user to automatically lock income.

**Steps:**
1. Create lock rule via API or frontend:
   ```bash
   curl -X POST http://localhost:8000/api/locks/rules \
     -H "Authorization: Bearer YOUR_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "user_id": 1,
       "lock_type": "percentage",
       "lock_amount": null,
       "lock_percentage": 30,
       "lock_period_days": 30,
       "target_account_id": "bills_account_id",
       "enabled": true
     }'
   ```

2. Or via frontend:
   - Navigate to "Lock Rules" or "Settings"
   - Create rule: "Lock 30% of income for 30 days"
   - Set target account to bills account

3. Verify rule is stored:
   ```sql
   SELECT 
       rule_id,
       user_id,
       lock_type,
       lock_amount,
       lock_percentage,
       lock_period_days,
       target_account_id,
       enabled,
       created_at
   FROM lock_rules
   WHERE user_id = 1;
   ```

**Checklist:**
- [ ] Lock rule is created successfully
- [ ] Rule type is set (amount or percentage)
- [ ] Lock amount/percentage is set
- [ ] Lock period is set
- [ ] Target account (bills account) is specified
- [ ] Rule is enabled
- [ ] Rule is stored in database

**Expected Result:** Lock rule is created and stored correctly.

---

### 3.3 Trigger Lock Logic

**Objective:** Verify locking logic moves funds to bills account.

**Steps:**
1. Trigger lock processing:
   - Call endpoint: `/api/locks/process?user_id=1`
   - Or wait for scheduled job
   - Or manually trigger via admin panel

2. Verify lock record is created:
   ```sql
   SELECT 
       lock_id,
       user_id,
       source_account_id,
       target_account_id,
       locked_amount,
       lock_start_date,
       lock_end_date,
       status,
       created_at
   FROM locks
   WHERE user_id = 1
   ORDER BY created_at DESC
   LIMIT 1;
   ```

3. Verify account balances:
   ```sql
   -- Check main account balance (should decrease)
   SELECT 
       account_id,
       balance,
       available_balance,
       locked_balance
   FROM account_balances
   WHERE user_id = 1 
     AND account_id = 'main_account_id';

   -- Check bills account balance (should increase)
   SELECT 
       account_id,
       balance,
       available_balance
   FROM account_balances
   WHERE user_id = 1 
     AND account_id = 'bills_account_id';
   ```

4. Verify payment/transfer was initiated:
   ```sql
   SELECT 
       payment_id,
       user_id,
       from_account_id,
       to_account_id,
       amount,
       status,
       payment_type,
       created_at
   FROM payments
   WHERE user_id = 1
   ORDER BY created_at DESC
   LIMIT 1;
   ```

**Checklist:**
- [ ] Lock record is created in `locks` table
- [ ] Locked amount matches rule (percentage or fixed amount)
- [ ] Lock start and end dates are set correctly
- [ ] Lock status is "active"
- [ ] Main account balance decreases by locked amount
- [ ] Bills account balance increases by locked amount
- [ ] Payment/transfer record is created
- [ ] Payment status is "initiated" or "pending"
- [ ] In sandbox, payment is simulated (not real money)

**Expected Result:** 
- Lock is created and funds are moved to bills account
- All database records reflect the transaction
- Balances are updated correctly

---

## 4. Scheduled Bill Payments Flow

### 4.1 Create Bill Entries

**Objective:** Create multiple bill entries with different due dates and amounts.

**Steps:**
1. Create bill entries via API or frontend:

**Bill 1: Rent**
```bash
curl -X POST http://localhost:8000/api/bills \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "bill_name": "Rent",
    "amount": 1200.00,
    "currency": "GBP",
    "due_date": "2024-02-01",
    "recipient_account_id": "landlord_account_id",
    "recipient_name": "Landlord Ltd",
    "recurring": true,
    "recurring_frequency": "monthly"
  }'
```

**Bill 2: Utility**
```bash
curl -X POST http://localhost:8000/api/bills \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "bill_name": "Electricity",
    "amount": 85.50,
    "currency": "GBP",
    "due_date": "2024-02-05",
    "recipient_account_id": "utility_account_id",
    "recipient_name": "Energy Co",
    "recurring": true,
    "recurring_frequency": "monthly"
  }'
```

**Bill 3: Subscription**
```bash
curl -X POST http://localhost:8000/api/bills \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "bill_name": "Netflix",
    "amount": 15.99,
    "currency": "GBP",
    "due_date": "2024-02-10",
    "recipient_account_id": "netflix_account_id",
    "recipient_name": "Netflix",
    "recurring": true,
    "recurring_frequency": "monthly"
  }'
```

2. Verify bills are stored:
   ```sql
   SELECT 
       bill_id,
       user_id,
       bill_name,
       amount,
       due_date,
       status,
       recipient_account_id,
       created_at
   FROM bills
   WHERE user_id = 1
   ORDER BY due_date;
   ```

**Checklist:**
- [ ] All 3 bills are created successfully
- [ ] Bill names are correct
- [ ] Amounts are correct
- [ ] Due dates are set correctly
- [ ] Recipient account IDs are set
- [ ] Recurring flags are set (if applicable)
- [ ] Initial status is "pending" or "scheduled"

**Expected Result:** All bill entries are created and stored in database.

---

### 4.2 Advance Schedule for Testing

**Objective:** Manually advance the schedule to test bill payment processing.

**Option A: Set Due Dates to Today**
1. Update bill due dates to today:
   ```sql
   UPDATE bills
   SET due_date = CURRENT_DATE
   WHERE user_id = 1
     AND status = 'pending';
   ```

**Option B: Call Internal Processing Function**
1. Call bill processing endpoint:
   ```bash
   curl -X POST http://localhost:8000/api/bills/process-today \
     -H "Authorization: Bearer YOUR_JWT_TOKEN"
   ```

**Option C: Run Scheduler Job Manually**
1. If using a scheduled job, trigger it manually:
   ```bash
   # Example: Run scheduler script
   python scripts/process_bills.py --user-id 1
   ```

**Checklist:**
- [ ] Due dates are updated to today (if Option A)
- [ ] Processing endpoint/function is accessible
- [ ] Scheduler job can be triggered manually

---

### 4.3 Process Today's Bills

**Objective:** Verify system processes bills due today and initiates payments.

**Steps:**
1. Trigger bill processing (using method from 4.2)

2. Verify each bill is processed:

**For Bill 1 (Rent - £1200):**
```sql
-- Check bill status updated
SELECT 
    bill_id,
    bill_name,
    amount,
    status,
    paid_at,
    payment_id
FROM bills
WHERE bill_id = 'bill_1_id';
```

```sql
-- Check payment was initiated
SELECT 
    payment_id,
    user_id,
    from_account_id,
    to_account_id,
    amount,
    status,
    payment_type,
    initiated_at
FROM payments
WHERE bill_id = 'bill_1_id';
```

3. Repeat for Bill 2 and Bill 3

**Checklist for Each Bill:**
- [ ] System checks locked balance in bills account
- [ ] If sufficient balance, payment is initiated
- [ ] Payment is created in `payments` table
- [ ] Payment status is "initiated" or "pending"
- [ ] Bill status is updated (e.g., "pending" → "paid" or "processing")
- [ ] `paid_at` timestamp is set (when payment succeeds)
- [ ] `payment_id` is linked to bill
- [ ] Transaction/audit record is created
- [ ] In sandbox, payment is simulated (not real money)

**Expected Result:** 
- All bills due today are processed
- Payments are initiated for each bill
- Database records are updated correctly
- Bills account balance decreases by total amount

---

### 4.4 Verify Payment Status Updates

**Objective:** Confirm payment statuses are tracked correctly.

**Steps:**
1. Check payment statuses:
   ```sql
   SELECT 
       p.payment_id,
       b.bill_name,
       p.amount,
       p.status,
       p.initiated_at,
       p.completed_at,
       p.failed_at,
       p.error_message
   FROM payments p
   JOIN bills b ON p.bill_id = b.bill_id
   WHERE p.user_id = 1
     AND p.created_at >= CURRENT_DATE
   ORDER BY p.initiated_at;
   ```

2. Verify audit trail:
   ```sql
   SELECT 
       audit_id,
       user_id,
       event_type,
       entity_type,
       entity_id,
       details,
       created_at
   FROM audit_log
   WHERE user_id = 1
     AND event_type IN ('bill_paid', 'payment_initiated', 'payment_completed')
     AND created_at >= CURRENT_DATE
   ORDER BY created_at;
   ```

**Checklist:**
- [ ] Payment statuses are tracked
- [ ] Status transitions are logged (initiated → completed/failed)
- [ ] Timestamps are recorded (initiated_at, completed_at)
- [ ] Error messages are captured (if payment fails)
- [ ] Audit log entries are created
- [ ] Bill statuses reflect payment status

**Expected Result:** Complete payment lifecycle is tracked in database.

---

## 5. Failure/Edge-Case Tests

### 5.1 Insufficient Funds Test

**Objective:** Verify system handles bills that exceed locked balance.

**Steps:**
1. Create a bill with amount exceeding locked balance:
   ```bash
   curl -X POST http://localhost:8000/api/bills \
     -H "Authorization: Bearer YOUR_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "user_id": 1,
       "bill_name": "Large Bill",
       "amount": 10000.00,
       "currency": "GBP",
       "due_date": "2024-02-01",
       "recipient_account_id": "recipient_id"
     }'
   ```

2. Set due date to today and trigger processing:
   ```sql
   UPDATE bills
   SET due_date = CURRENT_DATE
   WHERE bill_name = 'Large Bill';
   ```

3. Trigger bill processing (from 4.2)

4. Verify system behavior:
   ```sql
   -- Check bill status
   SELECT 
       bill_id,
       bill_name,
       amount,
       status,
       error_message
   FROM bills
   WHERE bill_name = 'Large Bill';

   -- Check if payment was attempted
   SELECT 
       payment_id,
       status,
       error_message
   FROM payments
   WHERE bill_id = (SELECT bill_id FROM bills WHERE bill_name = 'Large Bill');
   ```

**Checklist:**
- [ ] System checks locked balance before initiating payment
- [ ] Payment is NOT initiated (no payment record created, or status = "failed")
- [ ] Bill status is set to "failed" or "insufficient_funds"
- [ ] Error message is stored (e.g., "Insufficient locked balance")
- [ ] Error is surfaced via API response
- [ ] Frontend displays clear error message to user
- [ ] No funds are deducted from bills account

**Expected Result:** 
- System prevents payment when insufficient funds
- Clear error is recorded and displayed
- No unauthorized transactions occur

---

### 5.2 Token Expiry and Refresh Test

**Objective:** Verify token refresh logic works when access token expires.

**Steps:**
1. **Simulate Token Expiry:**
   ```sql
   -- Set access token expiration to past
   UPDATE bank_connections
   SET expires_at = NOW() - INTERVAL '1 hour'
   WHERE user_id = 1;
   ```

2. **Attempt API call that requires token:**
   ```bash
   curl -X GET http://localhost:8000/api/accounts/balance \
     -H "Authorization: Bearer YOUR_JWT_TOKEN"
   ```

3. **Verify refresh logic:**
   - Check backend logs for refresh attempt
   - Verify refresh token is used to get new access token
   - Verify new access token is stored

4. **Check database:**
   ```sql
   SELECT 
       user_id,
       access_token_hash,
       refresh_token_hash,
       expires_at,
       last_refreshed_at
   FROM bank_connections
   WHERE user_id = 1;
   ```

**Alternative: Revoke Connection in TrueLayer**
1. In TrueLayer sandbox dashboard, revoke the connection
2. Attempt to use the connection
3. Verify reconnection flow is triggered

**Checklist:**
- [ ] System detects expired token
- [ ] Refresh token is used to obtain new access token
- [ ] New access token is stored in database
- [ ] New expiration timestamp is set
- [ ] API call succeeds after refresh
- [ ] If refresh fails, reconnection flow is triggered
- [ ] User is notified if reconnection is required
- [ ] Frontend shows clear message about reconnection

**Expected Result:** 
- Token refresh works automatically
- User experience is seamless (no manual reconnection needed)
- If refresh fails, clear reconnection path is provided

---

### 5.3 Multiple Bills on Same Day

**Objective:** Test processing multiple bills due on the same day.

**Steps:**
1. Create 3 bills all due on the same date
2. Ensure total amount is within locked balance
3. Trigger processing
4. Verify all bills are processed correctly

**Checklist:**
- [ ] All bills are processed
- [ ] Payments are initiated for each bill
- [ ] Bills account balance decreases by total amount
- [ ] No duplicate payments are created
- [ ] All bills are marked as paid/processing
- [ ] Order of processing is consistent (e.g., by bill_id or due_date)

**Expected Result:** Multiple bills are processed correctly in a single run.

---

### 5.4 Partial Payment Scenario

**Objective:** Test scenario where locked balance can pay some bills but not all.

**Steps:**
1. Set locked balance to £500
2. Create 3 bills:
   - Bill A: £200 (should pay)
   - Bill B: £250 (should pay)
   - Bill C: £300 (should fail - exceeds remaining balance)
3. All due on same day
4. Trigger processing

**Checklist:**
- [ ] Bills A and B are paid successfully
- [ ] Bill C is marked as failed/insufficient_funds
- [ ] Bills account balance is £450 (200 + 250)
- [ ] Error message for Bill C is clear
- [ ] User is notified about partial payment success

**Expected Result:** System processes what it can and fails gracefully for the rest.

---

## 6. Webhooks and State Sync

### 6.1 Webhook Configuration

**Objective:** Configure TrueLayer webhook URL for payment status updates.

**Steps:**
1. **Set up webhook endpoint in your backend:**
   - Ensure endpoint exists: `/webhooks/truelayer`
   - Endpoint should accept POST requests
   - Endpoint should verify webhook signature

2. **Configure in TrueLayer:**
   - Log into TrueLayer Developer Portal
   - Navigate to your sandbox app
   - Go to "Webhooks" section
   - Add webhook URL: `https://your-domain.com/webhooks/truelayer`
   - For local testing, use ngrok or similar:
     ```bash
     ngrok http 8000
     # Use ngrok URL: https://abc123.ngrok.io/webhooks/truelayer
     ```

3. **Verify webhook is registered:**
   - Check TrueLayer dashboard shows webhook URL
   - Status should be "Active" or "Verified"

**Checklist:**
- [ ] Webhook endpoint exists in backend
- [ ] Webhook URL is configured in TrueLayer
- [ ] For local testing, ngrok/tunnel is set up
- [ ] Webhook URL is accessible from internet
- [ ] Webhook signature verification is implemented

**Expected Result:** Webhook is configured and ready to receive events.

---

### 6.2 Webhook Authentication

**Objective:** Verify webhook requests are authenticated correctly.

**Steps:**
1. **Check webhook signature verification:**
   - Review your webhook endpoint code
   - Ensure it verifies TrueLayer webhook signature
   - Signature is in `X-TL-Signature` header

2. **Test with invalid signature:**
   - Send test webhook with wrong signature
   - Verify request is rejected (401/403)

3. **Test with valid signature:**
   - Use TrueLayer webhook testing tool (if available)
   - Or trigger a real event and capture webhook

**Checklist:**
- [ ] Webhook endpoint verifies `X-TL-Signature` header
- [ ] Invalid signatures are rejected
- [ ] Valid signatures are accepted
- [ ] Signature verification uses correct algorithm (usually HMAC-SHA256)
- [ ] Webhook secret is stored securely (not in code)

**Expected Result:** Only authenticated webhooks are processed.

---

### 6.3 Payment Status Webhook

**Objective:** Verify webhook updates payment status correctly.

**Steps:**
1. **Initiate a sandbox payment** (from section 4.3)

2. **Wait for webhook or trigger manually:**
   - TrueLayer should send webhook when payment status changes
   - Or use TrueLayer sandbox tools to simulate webhook

3. **Verify webhook is received:**
   - Check backend logs for webhook receipt
   - Verify webhook payload is logged (sanitized)

4. **Verify payment status is updated:**
   ```sql
   SELECT 
       payment_id,
       status,
       updated_at,
       webhook_received_at
   FROM payments
   WHERE payment_id = 'payment_id_from_step_1'
   ORDER BY updated_at DESC;
   ```

5. **Check audit log:**
   ```sql
   SELECT 
       event_type,
       details,
       created_at
   FROM audit_log
   WHERE entity_type = 'payment'
     AND entity_id = 'payment_id_from_step_1'
   ORDER BY created_at;
   ```

**Checklist:**
- [ ] Webhook is received by your endpoint
- [ ] Webhook is authenticated (signature verified)
- [ ] Payment status is updated in database
- [ ] Status transitions are logged (e.g., "initiated" → "succeeded")
- [ ] `webhook_received_at` timestamp is set
- [ ] Audit log entry is created
- [ ] API/UI reflects updated status
- [ ] Bill status is updated if payment succeeds

**Expected Webhook Payload Example:**
```json
{
  "event_type": "payment_status_changed",
  "payment_id": "payment_123",
  "status": "succeeded",
  "timestamp": "2024-02-01T10:30:00Z"
}
```

**Expected Result:** 
- Webhook is received and processed
- Payment status is updated correctly
- System state is synchronized with TrueLayer

---

### 6.4 Webhook Error Handling

**Objective:** Verify system handles webhook errors gracefully.

**Steps:**
1. **Test with malformed payload:**
   - Send webhook with invalid JSON
   - Verify system returns 400 and logs error

2. **Test with unknown payment ID:**
   - Send webhook for non-existent payment
   - Verify system handles gracefully (logs warning, returns 200)

3. **Test with duplicate webhook:**
   - Send same webhook twice
   - Verify idempotency (no duplicate processing)

4. **Test webhook timeout:**
   - Simulate slow processing
   - Verify TrueLayer retry mechanism works

**Checklist:**
- [ ] Malformed webhooks are rejected (400)
- [ ] Unknown payment IDs are handled gracefully
- [ ] Duplicate webhooks are ignored (idempotency)
- [ ] Errors are logged for debugging
- [ ] Webhook endpoint returns appropriate status codes
- [ ] System doesn't crash on webhook errors

**Expected Result:** System is resilient to webhook errors.

---

## Test Execution Summary

### Pre-Test Checklist
- [ ] TrueLayer sandbox app configured
- [ ] Environment variables set (.env file)
- [ ] Backend API running
- [ ] Frontend accessible
- [ ] Database accessible
- [ ] Test user created (user_id = 1)

### Test Results Tracking

| Test Section | Status | Notes | Date |
|-------------|--------|-------|------|
| 1. Core Sandbox Configuration | ⬜ Pass / ⬜ Fail | | |
| 2. Connect Bank and Store Tokens | ⬜ Pass / ⬜ Fail | | |
| 3. Simulate Income and Locking | ⬜ Pass / ⬜ Fail | | |
| 4. Scheduled Bill Payments | ⬜ Pass / ⬜ Fail | | |
| 5. Failure/Edge Cases | ⬜ Pass / ⬜ Fail | | |
| 6. Webhooks and State Sync | ⬜ Pass / ⬜ Fail | | |

### Critical Issues Found
1. 
2. 
3. 

### Notes
- 

---

## Post-Test Actions

1. **Document any issues found** in this test plan
2. **Fix critical issues** before production
3. **Re-run failed tests** after fixes
4. **Update production configuration** based on sandbox learnings
5. **Prepare production TrueLayer app** with production credentials
6. **Update redirect URIs** for production domain
7. **Set up production webhook URLs**
8. **Test production environment** with small test transactions first

---

## Additional Resources

- [TrueLayer Sandbox Documentation](https://docs.truelayer.com/)
- [TrueLayer API Reference](https://docs.truelayer.com/api-reference)
- [TrueLayer Webhook Guide](https://docs.truelayer.com/webhooks)
- Internal API Documentation: `backend/docs/API_REFERENCE.md` (if exists)

---

**Test Plan Version:** 1.0  
**Last Updated:** 2024  
**Maintained By:** Development Team

