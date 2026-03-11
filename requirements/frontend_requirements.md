# Minerva — Frontend Implementation Requirements

> Derived from `initial_requirements.md` and the UI design code in `ui designs/code/src/`.
> The UI design folder contains reference component implementations for all screens.
> This document is the single source of truth for the React frontend implementation.

---

## 1. Technology Stack

| Concern | Choice |
|---|---|
| Framework | React 18 (TypeScript) |
| Routing | React Router v6 |
| Auth | Firebase Auth (Google OAuth 2.0 provider) |
| UI components | shadcn/ui (Radix UI primitives + Tailwind CSS) |
| Icons | Lucide React (via `SafeIcon` wrapper) |
| State management | React `useState` / `useContext` (no Redux — scope is small) |
| HTTP client | `fetch` / `axios` with interceptors for auth token injection |
| WebSocket | Native browser `WebSocket` API |
| Audio | Web Audio API + `MediaRecorder` for mic streaming |
| Camera | `navigator.mediaDevices.getUserMedia` |
| Styling | Tailwind CSS |
| Build | Vite |
| Deployment | Firebase Hosting or Cloud Run |

---

## 2. Project Structure

```
frontend/
├── src/
│   ├── main.tsx                        # App entry point, router setup
│   ├── App.tsx                         # Root — auth guard, route definitions
│   │
│   ├── pages/
│   │   ├── LoginPage.tsx               # /login
│   │   ├── DashboardPage.tsx           # /dashboard
│   │   ├── SessionDetailPage.tsx       # /sessions/:sessionId
│   │   ├── LiveSessionPage.tsx         # /live
│   │   └── AuditTrailPage.tsx          # /audit
│   │
│   ├── components/
│   │   ├── common/
│   │   │   ├── AppHeader.tsx           # Sticky nav bar — logo, nav links, user menu
│   │   │   ├── PageContainer.tsx       # Max-width wrapper with padding
│   │   │   ├── SessionStatusBadge.tsx  # Status badge (active / completed)
│   │   │   ├── EmptyState.tsx          # Empty state with icon, message, CTA
│   │   │   └── SafeIcon.tsx            # Lucide icon wrapper with fallback
│   │   │
│   │   ├── dashboard/
│   │   │   ├── DashboardContent.tsx    # Full dashboard layout
│   │   │   ├── DashboardStats.tsx      # Stats bar (Total / Active / Completed / Photos)
│   │   │   └── SessionCard.tsx         # Clickable session card in the grid
│   │   │
│   │   ├── live-session/
│   │   │   ├── LiveSessionContent.tsx  # Full live session layout
│   │   │   ├── CameraPreview.tsx       # Camera feed + overlays
│   │   │   ├── SessionControls.tsx     # Start / Capture / End buttons
│   │   │   └── LiveTranscript.tsx      # Auto-scroll transcript panel
│   │   │
│   │   ├── session-detail/
│   │   │   ├── SessionDetailContent.tsx  # Full detail page layout
│   │   │   ├── SessionDetailHeader.tsx   # Title, ID, status, date meta
│   │   │   ├── TranscriptPanel.tsx       # Turn-by-turn transcript
│   │   │   ├── PhotoGallery.tsx          # Thumbnail grid + lightbox
│   │   │   ├── SOAPNoteSection.tsx       # S/O/A/P cards (2×2 grid)
│   │   │   └── ReasoningSection.tsx      # Gemini AI reasoning card
│   │   │
│   │   └── audit-trail/
│   │       ├── AuditTrailPage.tsx        # Full audit page layout
│   │       ├── AuditFilters.tsx          # Event type + date range filters
│   │       ├── AuditTable.tsx            # Paginated table of events
│   │       └── AuditPagination.tsx       # Prev / Next / page controls
│   │
│   ├── hooks/
│   │   ├── useAuth.ts                  # Firebase auth state + ID token
│   │   ├── useWebSocket.ts             # WebSocket connect / send / receive
│   │   ├── useMicStream.ts             # Microphone PCM capture via MediaRecorder
│   │   ├── useCameraStream.ts          # Camera getUserMedia + frame capture
│   │   └── useAudioPlayback.ts         # Web Audio API playback of Gemini audio
│   │
│   ├── services/
│   │   ├── api.ts                      # Axios instance with auth header interceptor
│   │   ├── sessionService.ts           # Session API calls
│   │   ├── attachmentService.ts        # Photo upload
│   │   └── auditService.ts             # Audit log API calls
│   │
│   ├── types/
│   │   ├── session.ts                  # ClinicalSession, ConversationTurn, Attachment, SOAPNote
│   │   └── audit.ts                    # AuditLogEntry
│   │
│   ├── contexts/
│   │   └── AuthContext.tsx             # Google user, ID token, sign-out
│   │
│   └── lib/
│       └── utils.ts                    # cn(), date formatters
│
├── public/
├── index.html
├── vite.config.ts
├── tailwind.config.ts
├── tsconfig.json
└── package.json
```

---

## 3. Authentication (`AuthContext`, `useAuth`, Firebase)

### Setup
- Use **Firebase Auth** with the Google provider.
- On mount, `onAuthStateChanged` listener sets `user` and fetches the ID token.
- The ID token is refreshed automatically by Firebase every hour.

### `AuthContext`

```typescript
interface AuthContextValue {
  user: FirebaseUser | null
  idToken: string | null
  loading: boolean
  signInWithGoogle: () => Promise<void>
  signOut: () => Promise<void>
}
```

### Auth guard (route protection)
- All routes except `/login` are wrapped in `<RequireAuth>`.
- If `user` is null and `loading` is false, redirect to `/login`.

### Token injection (`services/api.ts`)
```typescript
// Axios request interceptor
config.headers.Authorization = `Bearer ${await getIdToken()}`
```

### Logout flow
1. Call `POST /api/auth/logout` (fires audit event server-side).
2. Call `firebase.auth().signOut()`.
3. Navigate to `/login`.

### Demo mode
- The login page includes a **"Demo Clinician"** button (as shown in `LoginForm.tsx`).
- In demo mode, skip Firebase auth. Use a hardcoded demo token or allow the backend to accept `X-Demo: true` header — scope is for hackathon demo only.
- Demo user: `dr_smith@hospital.org`

---

## 4. API Service Layer (`services/`)

### `services/api.ts` — Axios instance

```typescript
const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL })

// Request interceptor: inject Bearer token
api.interceptors.request.use(async (config) => {
  const token = await getIdToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
```

### `services/sessionService.ts`

```typescript
startSession(): Promise<{ session_id: string; created_at: string }>
endSession(sessionId: string): Promise<Session>
getSessions(params?: { status?: string; limit?: number; skip?: number }): Promise<Session[]>
getSession(sessionId: string): Promise<Session>
triggerEhrSync(sessionId: string): Promise<void>
```

### `services/attachmentService.ts`

```typescript
uploadPhoto(sessionId: string, blob: Blob): Promise<{ attachment_id: string; gcs_url: string; captured_at: string }>
getAttachments(sessionId: string): Promise<Attachment[]>
```

### `services/auditService.ts`

```typescript
getAuditLogs(params?: { event_type?: string; from_date?: string; to_date?: string; limit?: number; skip?: number }): Promise<AuditResponse>
```

---

## 5. TypeScript Types (`types/`)

### `types/session.ts`

```typescript
export interface ConversationTurn {
  role: 'user' | 'assistant'
  content: string
  timestamp: string       // ISO8601
  type: 'transcript' | 'gemini_response' | 'tool_call' | 'tool_result'
}

export interface Attachment {
  attachment_id: string
  gcs_url: string
  captured_at: string     // ISO8601
  source: 'hardware' | 'web'
}

export interface SOAPNote {
  subjective: string
  objective: string
  assessment: string
  plan: string
  recommended_actions: string[]
  generated_at: string
}

export interface Session {
  session_id: string
  user_id: string
  user_email: string
  status: 'active' | 'completed' | 'deleted'
  title: string | null
  created_at: string
  ended_at: string | null
  conversation: ConversationTurn[]
  attachments: Attachment[]
  summary: SOAPNote | null
  gemini_reasoning: string | null
  ehr_sync_status: 'pending' | 'success' | 'failed'
}
```

### `types/audit.ts`

```typescript
export interface AuditLogEntry {
  id: string
  timestamp: string
  user_id: string
  user_email: string
  event_type: string
  details: {
    session_id?: string
    ip_address?: string
    user_agent?: string
    extra?: Record<string, unknown>
  }
}

export interface AuditResponse {
  total: number
  items: AuditLogEntry[]
}
```

---

## 6. Pages

### 6.1 `/login` — Login Page

**Reference component:** `ui designs/code/src/components/login/LoginForm.tsx`

**Layout:**
- Full-viewport centered card.
- Minerva logo (Stethoscope icon + wordmark) above the card.
- Card contains: headline, subtext, Google Sign-In button, divider, Demo Clinician button.

**Behaviour:**
- **Sign in with Google** → `signInWithGoogle()` from `AuthContext` → Firebase Google popup → on success, navigate to `/dashboard`.
- **Demo Clinician** → set demo session state, navigate to `/dashboard`.
- Show error message inside card if sign-in fails.
- Show loading spinner state on the button while auth is in progress.
- If user is already authenticated on mount, redirect immediately to `/dashboard`.

---

### 6.2 `/dashboard` — Clinical Sessions Dashboard

**Reference components:** `DashboardContent.tsx`, `SessionCard.tsx`, `DashboardStats.tsx`

**Layout (top to bottom):**
1. `AppHeader` (sticky)
2. Page header: "Clinical Sessions" title + session count + **Start New Session** button
3. `DashboardStats` bar (4 stat cards)
4. "Recent Sessions" section header
5. Session card grid (`clinical-grid` — responsive, 1 col mobile / 2 col tablet / 3 col desktop)
6. `EmptyState` if no sessions

**Stats bar (4 cards):**
| Stat | Icon | Colour |
|---|---|---|
| Total Sessions | Folder | primary |
| Active Now | Activity | success/green |
| Completed | CheckCircle2 | muted |
| Total Photos | Camera | blue-500 |

**Session card (`SessionCard`):**
- Short session ID in monospace chip
- `SessionStatusBadge` (active = green, completed = muted)
- AI-generated title (line-clamp-2)
- Date + time row
- Transcript preview: turn count + first turn content (line-clamp-2)
- Attachment count row (shown only if > 0)
- "View Details" outline button
- Full card is clickable (keyboard accessible: Enter/Space)
- Hover: `shadow-lg`, `border-primary/50`

**Interactions:**
- **Start New Session** → navigate to `/live`
- Click session card → navigate to `/sessions/:session_id`
- On mount: `GET /api/sessions` — fetch and display user's sessions
- Write audit event `VIEW_DASHBOARD` on page load (handled server-side via authenticated API call)

---

### 6.3 `/sessions/:sessionId` — Session Detail

**Reference components:** `SessionDetailContent.tsx`, `SessionDetailHeader.tsx`, `TranscriptPanel.tsx`, `PhotoGallery.tsx`, `SOAPNoteSection.tsx`, `ReasoningSection.tsx`

**Layout (top to bottom, `max-w-4xl`):**
1. `AppHeader`
2. `SessionDetailHeader` card
3. "Conversation Transcript" section → `TranscriptPanel`
4. "Captured Photos" section → `PhotoGallery` (shown only if attachments exist)
5. "Clinical Summary (SOAP)" section → `SOAPNoteSection` (shown only if summary exists)
6. "AI Reasoning" section → `ReasoningSection` (shown only if reasoning exists)

#### `SessionDetailHeader`
- Session title (h1, text-3xl)
- Session ID with FileText icon
- `SessionStatusBadge`
- Session date/time (formatted: "March 11, 2026, 02:30:15 PM")
- Transcript turn count

#### `TranscriptPanel`
- Scrollable list of `ConversationTurn` items
- User turns: left border `border-primary/20`, User icon (blue circle)
- Assistant turns: left border `border-success/20`, background `bg-success/5`, Sparkles icon (green circle)
- Each turn: role label + timestamp header, then content text
- Role labels: "You" (user) / "Gemini" (assistant)

#### `PhotoGallery`
- Thumbnail grid: 2 cols mobile / 3 cols tablet / 4 cols desktop
- Each thumbnail: 160px height, `object-cover`, hover scale + zoom icon overlay + gradient caption (description + timestamp)
- Click → opens **lightbox dialog** (full-screen, black background)
- Lightbox: full `object-contain` image, gradient caption bar, prev/next arrow buttons, close X button
- Keyboard: ArrowLeft/ArrowRight to navigate, Escape to close

#### `SOAPNoteSection`
- 2×2 responsive grid of cards (1 col mobile, 2 col desktop)
- Each card has distinct colour border:
  - **Subjective** — blue (`bg-blue-50 border-blue-200`)
  - **Objective** — green (`bg-green-50 border-green-200`)
  - **Assessment** — amber (`bg-amber-50 border-amber-200`)
  - **Plan** — purple (`bg-purple-50 border-purple-200`)
- Each card: icon + label header, plain text content

> **Note:** The backend returns `soap_note` as a single string. The frontend must parse it into S/O/A/P sections. Parsing strategy: split on section headings `Subjective:`, `Objective:`, `Assessment:`, `Plan:`. If headings are not present, display the full text in the Subjective card and leave others empty.

#### `ReasoningSection`
- Single card: `border-primary/20`, `bg-primary/5`
- Brain icon + "Gemini AI Reasoning" title
- Plain text content

**Interactions:**
- On mount: `GET /api/sessions/:sessionId` — load full session
- Write audit event `VIEW_SESSION` (server-side on authenticated GET)
- If session not found: show `EmptyState` with "Back to Dashboard" link

---

### 6.4 `/live` — Live Session Interface

**Reference components:** `LiveSessionContent.tsx`, `CameraPreview.tsx`, `SessionControls.tsx`, `LiveTranscript.tsx`

**Layout:** Full viewport height minus header (64px). No `PageContainer` — full bleed.

```
┌─────────────────────────────┐  ← AppHeader (64px)
│                             │
│      CameraPreview          │  flex-[3] — 60% height
│      (camera feed)          │
│                             │
├─────────────────────────────┤
│   Transcript header bar     │
│   LiveTranscript            │  flex-[2] — 40% height, scrollable
│                             │
├─────────────────────────────┤
│   SessionControls           │  fixed height bottom bar
└─────────────────────────────┘
```

#### `CameraPreview`
- `<video autoPlay playsInline muted>` element, `object-cover` fill
- **Loading state:** spinner overlay while `loadedmetadata` event hasn't fired
- **Permission denied:** `CameraOff` icon + "Camera Access Required" message overlay
- **Recording indicator:** top-left pill `"Streaming Live"` with animated red dot — shown when `isRecording` is true
- Camera: `facingMode: 'environment'` (rear camera on mobile)
- Error overlay: dark backdrop with alert card — shown for session errors

#### `LiveTranscript`
- `ScrollArea` — auto-scrolls to bottom on each new entry
- Same turn styling as `TranscriptPanel` in session detail
- Animated entry: `animate-in fade-in slide-in-from-bottom-2`
- Mic pulsing icon in header bar when recording is active
- "Live Analysis Active" indicator (green dot, pulsing) in header when recording

#### `SessionControls` (bottom bar)

**Before session starts (idle state):**
- Single full-width **Start Live Session** button (primary, PlayCircle icon)

**During session (active state):**
- **Capture Photo** button — outline, Camera icon, `border-primary/50 text-primary`
- **End Session** button — destructive variant, StopCircle icon, `min-w-48`
- REC indicator pill (pulsing red dot + "REC." + "AUDIO ON") — hidden on mobile

**Interactions & data flow:**

**Start Session:**
1. Call `POST /api/sessions/start` → receive `session_id`
2. Set `isRecording = true`, store `session_id`
3. Open WebSocket: `new WebSocket(${WS_BASE_URL}/ws/session/${session_id}?token=${idToken})`
4. Start mic capture via `useMicStream`: PCM 16kHz, 16-bit, mono
5. Send audio chunks over WebSocket as binary frames
6. Receive binary audio from WebSocket → play via `useAudioPlayback`
7. Receive text messages from WebSocket → append to transcript

**Capture Photo:**
1. Call `canvas.drawImage(videoElement)` to capture current camera frame
2. Convert canvas to Blob (JPEG, quality 0.85)
3. Call `POST /api/sessions/:id/attachments` via `attachmentService.uploadPhoto()`
4. Append `[Photo captured]` entry to live transcript

**End Session:**
1. Close WebSocket (`ws.close()`)
2. Stop mic stream tracks
3. Call `POST /api/sessions/:id/end`
4. Navigate to `/sessions/:sessionId`

**Gemini audio response:**
- Binary frames received on WebSocket → decoded and played via Web Audio API
- Text response received on WebSocket → appended to transcript with `role: 'assistant'`

**Error handling:**
- Camera/mic permission denied: show error overlay in camera preview
- WebSocket disconnect: show toast + attempt reconnect once
- Start/end session API failure: show inline error message in controls area

---

### 6.5 `/audit` — Audit Trail

**Reference components:** `AuditTrailPage.tsx`, `AuditFilters.tsx`, `AuditTable.tsx`, `AuditPagination.tsx`

**Layout:**
1. `AppHeader`
2. Page header: "Audit Trail" title + description
3. `AuditFilters` card
4. Result count text ("Showing X to Y of Z entries")
5. `AuditTable`
6. `AuditPagination` (shown only if > 1 page)
7. Empty state message with "Clear filters" link (shown when 0 results)

#### `AuditFilters`
- Card with "Filters" header and "Clear all" link (shown when filters active)
- 3-column grid (1 col mobile, 3 col desktop):
  - **Event Type** — `<Select>` dropdown with all event types
  - **From Date** — `<Input type="date">`
  - **To Date** — `<Input type="date">`
- On filter change: reset to page 1, re-fetch from API

**Event type options in dropdown:**
`LOGIN`, `LOGOUT`, `START_SESSION`, `END_SESSION`, `VIEW_SESSION`, `VIEW_DASHBOARD`, `CAPTURE_PHOTO`, `VIEW_AUDIT`, `EHR_SYNC_SUCCESS`, `EHR_SYNC_FAILED`, `EHR_SYNC_RETRY`

#### `AuditTable`
Columns: **Timestamp** | **User** | **Event Type** | **Details**

- Timestamp: formatted as "Mar 11, 2026, 02:30:15 PM"
- User: `user_email` field
- Event Type: coloured `<Badge>` with icon (see colour map below)
- Details: `details.session_id` or `details.extra` summarised as text, truncated with `max-w-md truncate`

**Event type badge colours:**
| Event | Icon | Colour |
|---|---|---|
| `LOGIN` | LogIn | green |
| `LOGOUT` | LogOut | red |
| `START_SESSION` | Play | green |
| `END_SESSION` | Square | orange |
| `VIEW_DASHBOARD` | LayoutDashboard | blue |
| `VIEW_SESSION` | FileText | blue |
| `CAPTURE_PHOTO` | Camera | purple |
| `VIEW_AUDIT` | Shield | gray |
| `EHR_SYNC_SUCCESS` | CheckCircle2 | green |
| `EHR_SYNC_FAILED` | AlertCircle | red |
| `EHR_SYNC_RETRY` | RefreshCw | orange |

#### `AuditPagination`
- Items per page: 10
- Prev / page number buttons / Next
- Shows page `X of Y`

**Interactions:**
- On mount and on filter change: `GET /api/audit` with query params
- Write audit event `VIEW_AUDIT` (server-side on authenticated API call)

---

## 7. Common Components

### `AppHeader`
- Sticky top, `z-50`, `backdrop-blur`
- Logo: Stethoscope icon (primary bg, white icon) + "Minerva" wordmark
- Desktop nav: Dashboard | Live Session | Audit Trail — `ghost` variant, `secondary` when active
- User dropdown: Avatar (Google picture → initials fallback), email, Sign Out (destructive)
- Mobile: hamburger menu → full-width nav stack below header
- Sign out: calls `POST /api/auth/logout`, then Firebase `signOut()`, then navigates to `/login`

### `SessionStatusBadge`
```
active    → green background, pulsing dot, "Active"
completed → muted background, checkmark, "Completed"
deleted   → red background, "Deleted"
```
Two sizes: `sm` (session cards) and `md` (session detail header).

### `EmptyState`
- Centred layout: icon (48px muted), heading, description, optional CTA button/link.
- Used on: dashboard (no sessions), session detail (not found), audit trail (no results).

### `SafeIcon`
- Thin wrapper around Lucide icons by string name.
- Falls back to a neutral square icon if the named icon doesn't exist — prevents runtime crashes.

---

## 8. Custom Hooks

### `useAuth` — Firebase auth state
```typescript
const { user, idToken, loading, signInWithGoogle, signOut } = useAuth()
```

### `useWebSocket(url: string)` — WebSocket lifecycle
```typescript
const { sendBinary, lastBinaryMessage, lastTextMessage, isConnected, disconnect } = useWebSocket(url)
```
- Exposes `sendBinary(data: ArrayBuffer)` for sending PCM audio
- `lastBinaryMessage` triggers audio playback
- `lastTextMessage` triggers transcript append

### `useMicStream()` — Microphone PCM capture
```typescript
const { start, stop, isCapturing } = useMicStream({ onChunk: (pcm: ArrayBuffer) => void })
```
- Uses `AudioContext` + `ScriptProcessorNode` (or `AudioWorkletNode`) to get 16kHz, 16-bit PCM chunks
- `onChunk` callback called for each audio chunk — fed into `sendBinary`

### `useCameraStream(videoRef)` — Camera access + frame capture
```typescript
const { stream, isReady, hasPermission, captureFrame } = useCameraStream(videoRef)
```
- `captureFrame()` returns `Blob` (JPEG) from current video frame via canvas

### `useAudioPlayback()` — Web Audio API speaker output
```typescript
const { enqueue } = useAudioPlayback()
```
- Accepts `ArrayBuffer` PCM audio bytes
- Decodes and plays in order via `AudioContext`

---

## 9. Environment Variables

```bash
# frontend/.env
VITE_API_BASE_URL=https://your-backend.run.app
VITE_WS_BASE_URL=wss://your-backend.run.app
VITE_FIREBASE_API_KEY=
VITE_FIREBASE_AUTH_DOMAIN=
VITE_FIREBASE_PROJECT_ID=
VITE_FIREBASE_APP_ID=
```

---

## 10. Routing (`App.tsx`)

```typescript
<Routes>
  <Route path="/login" element={<LoginPage />} />
  <Route element={<RequireAuth />}>
    <Route path="/dashboard" element={<DashboardPage />} />
    <Route path="/sessions/:sessionId" element={<SessionDetailPage />} />
    <Route path="/live" element={<LiveSessionPage />} />
    <Route path="/audit" element={<AuditTrailPage />} />
    <Route path="/" element={<Navigate to="/dashboard" />} />
  </Route>
</Routes>
```

`RequireAuth` — layout route that checks `useAuth().user`. Renders `<Outlet />` when authenticated, redirects to `/login` when not.

---

## 11. `package.json` — Key Dependencies

```json
{
  "dependencies": {
    "react": "^18.3.0",
    "react-dom": "^18.3.0",
    "react-router-dom": "^6.22.0",
    "firebase": "^10.10.0",
    "axios": "^1.6.0",
    "@radix-ui/react-dialog": "latest",
    "@radix-ui/react-dropdown-menu": "latest",
    "@radix-ui/react-select": "latest",
    "@radix-ui/react-scroll-area": "latest",
    "@radix-ui/react-avatar": "latest",
    "@radix-ui/react-tabs": "latest",
    "lucide-react": "^0.363.0",
    "clsx": "^2.1.0",
    "tailwind-merge": "^2.2.0",
    "class-variance-authority": "^0.7.0",
    "sonner": "^1.4.0"
  },
  "devDependencies": {
    "typescript": "^5.4.0",
    "vite": "^5.2.0",
    "@vitejs/plugin-react": "^4.2.0",
    "tailwindcss": "^3.4.0",
    "autoprefixer": "^10.4.0",
    "postcss": "^8.4.0"
  }
}
```

---

## 12. SOAP Note Parsing (Frontend Logic)

The backend returns `summary.soap_note` as a single string. The `SOAPNoteSection` component must parse it into S/O/A/P fields.

```typescript
function parseSOAPNote(raw: string): { subjective: string; objective: string; assessment: string; plan: string } {
  const sections = { subjective: '', objective: '', assessment: '', plan: '' }
  const patterns = [
    { key: 'subjective',  regex: /Subjective[:\s]+([\s\S]*?)(?=Objective|$)/i },
    { key: 'objective',   regex: /Objective[:\s]+([\s\S]*?)(?=Assessment|$)/i },
    { key: 'assessment',  regex: /Assessment[:\s]+([\s\S]*?)(?=Plan|$)/i },
    { key: 'plan',        regex: /Plan[:\s]+([\s\S]*?)$/i },
  ]
  for (const { key, regex } of patterns) {
    const match = raw.match(regex)
    if (match) sections[key as keyof typeof sections] = match[1].trim()
  }
  // Fallback: if no headings found, put full text in subjective
  if (!sections.subjective && !sections.objective) {
    sections.subjective = raw
  }
  return sections
}
```

---

## 13. Non-Functional Requirements

- **Mobile-first:** Live session page (`/live`) is the primary mobile target — design tested at 375px width. All other pages responsive at 768px+.
- **Performance:** Dashboard session list loads within 2s. Use skeleton loaders during fetch.
- **Accessibility:** All interactive elements keyboard-accessible (tabIndex, onKeyDown for cards). ARIA labels on icon-only buttons.
- **No audio persisted:** Raw mic audio is streamed directly over WebSocket and never stored in browser memory beyond the current chunk.
- **Token refresh:** Firebase handles token refresh automatically. The Axios interceptor always calls `getIdToken()` (which returns cached if fresh, refreshes if expired).
- **Error boundaries:** Wrap page-level components in React `ErrorBoundary` to prevent full-page crashes.
- **Dark mode:** shadcn/ui and Tailwind CSS support `dark:` variants. The UI designs reference `dark:bg-blue-950` etc. — implement system preference detection via `prefers-color-scheme`.

---

## 14. Migrating from UI Design Code

The `ui designs/code/src/` folder contains fully-formed reference components. When building the production frontend:

| UI design file | Maps to production file |
|---|---|
| `components/login/LoginForm.tsx` | `components/` + wire real Firebase auth |
| `components/dashboard/DashboardContent.tsx` | Replace `MOCK_SESSIONS` with `sessionService.getSessions()` |
| `components/dashboard/SessionCard.tsx` | Use as-is, update href format to React Router `<Link>` |
| `components/dashboard/DashboardStats.tsx` | Use as-is |
| `components/live-session/LiveSessionContent.tsx` | Replace mock handlers with real WebSocket + API calls |
| `components/live-session/CameraPreview.tsx` | Use as-is |
| `components/live-session/SessionControls.tsx` | Use as-is |
| `components/live-session/LiveTranscript.tsx` | Use as-is |
| `components/session-detail/SessionDetailContent.tsx` | Replace mock data with `sessionService.getSession()` |
| `components/session-detail/SessionDetailHeader.tsx` | Use as-is |
| `components/session-detail/TranscriptPanel.tsx` | Use as-is |
| `components/session-detail/PhotoGallery.tsx` | Replace `attachment.url` with `attachment.gcs_url` |
| `components/session-detail/SOAPNoteSection.tsx` | Add SOAP parser for `soap_note` string |
| `components/session-detail/ReasoningSection.tsx` | Use as-is, map from `session.summary.gemini_reasoning` |
| `components/audit-trail/AuditTrailPage.tsx` | Replace `MOCK_AUDIT_LOGS` with `auditService.getAuditLogs()` |
| `components/audit-trail/AuditFilters.tsx` | Use as-is |
| `components/audit-trail/AuditTable.tsx` | Add `EHR_SYNC_*` event types to `EVENT_TYPE_CONFIG` |
| `components/audit-trail/AuditPagination.tsx` | Use as-is |
| `components/common/AppHeader.tsx` | Replace `window.location.href` with React Router `useNavigate` |
| `components/common/SessionStatusBadge.tsx` | Use as-is |
| `components/common/EmptyState.tsx` | Use as-is |
| `components/common/SafeIcon.tsx` | Use as-is |

---

*Document version: 1.0 — Frontend implementation spec for Minerva*
