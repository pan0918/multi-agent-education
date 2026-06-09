# Frontend Redesign Design

Date: 2026-06-08
Scope: `frontend/` with existing `python/` APIs as-is
Status: Drafted and self-reviewed

## Goal

Redesign the frontend into a polished learning workspace that feels like a modern education SaaS product rather than a basic chat demo. The redesign should preserve the current Python-backed learning flows while improving visual hierarchy, product clarity, and overall UI quality.

## In Scope

- Rework the frontend information architecture around a new default workspace view
- Redesign the visual system using Tailwind-first styling and shared theme tokens
- Improve chat, progress, and settings experiences so they feel like one product
- Make the UI responsive for desktop and mobile
- Fix frontend type or build issues directly encountered during the redesign

## Out of Scope

- Changes to Java or Go implementations
- Backend API redesign beyond small compatibility adjustments required by the UI
- Authentication, multi-user identity, or persistence redesign
- Major Python agent behavior changes

## Product Direction

The chosen direction is a warm, professional "learning product" aesthetic:

- Education SaaS rather than admin console
- Calm and premium rather than flashy
- Warm earth-toned palette rather than default purple
- Strong card hierarchy, soft gradients, and deliberate spacing
- Chat remains central, but learning context is always visible

## Primary User Experience

The user should land in a single workspace that immediately answers:

1. What am I studying now?
2. How am I doing?
3. What should I do next?
4. How can I interact with the AI tutor right away?

The current separation between chat and progress will be softened by moving key progress and action context into the main workspace.

## Information Architecture

### Main Navigation

The product keeps three top-level areas:

- `Workspace`: new default home and primary learning surface
- `Progress`: deeper performance and mastery detail
- `Settings`: model and system configuration

### Workspace Layout

Desktop layout uses three columns:

- Left rail: brand, navigation, session status
- Center column: hero summary, chat stream, composer
- Right rail: learning context and recommended actions

Mobile layout collapses to a single column in this order:

- hero summary
- right-rail cards promoted above chat
- chat stream
- composer

## Screen Design

### Workspace

The workspace is the centerpiece of the redesign.

Sections:

- Hero summary
  - current learner label
  - average mastery
  - active knowledge point
  - next recommended action
- Chat panel
  - richer message styling
  - clearer agent identity
  - improved empty state
  - sticky composer area
- Learning context rail
  - current knowledge point card
  - mastery snapshot
  - weak points preview
  - strong points preview
  - quick actions for answer correct / answer wrong / ask follow-up

Behavior:

- Chat stays the primary interaction surface
- Context rail updates from existing progress and knowledge-point state
- Empty state guides the user into a first learning action instead of leaving a blank canvas

### Progress

The progress page becomes an analysis page rather than a simple stats sheet.

Sections:

- summary cards with clearer numeric hierarchy
- mastery distribution block
- weak points block
- strong points block
- overall progress bar and performance framing

The page should present conclusions first and detail second.

### Settings

The settings page becomes cleaner and more product-like:

- model provider selection is simplified visually
- fields get stronger layout and spacing
- save/test states are more legible
- explanatory copy becomes clearer and less noisy

## Visual System

### Color

Use a warm education-product palette:

- primary: terracotta / warm amber
- support neutrals: parchment, sand, slate
- accent states:
  - success: softened green
  - warning: golden amber
  - info: disciplined blue
  - danger: muted red

### Typography

- Larger, more expressive headings
- Cleaner body text hierarchy
- Smaller metadata text with intentional contrast
- Reduce the feeling that every element has the same visual weight

### Surfaces

- Soft layered backgrounds instead of flat white
- Consistent card radii and border treatment
- Subtle shadows with low visual noise
- Gradient accents used sparingly for hero and key status elements

### Motion

- Preserve light message-entry animation
- Add smooth transitions for cards, hover, and progress bars
- Keep motion purposeful and not decorative

## Component Redesign

### App Shell

- Replace the plain full-screen split with a stronger shell
- Add a background treatment and more intentional column proportions

### Sidebar

- Turn the current sidebar into a real product rail
- Improve active state, icon framing, and brand presence
- Show system status in a cleaner, less temporary style

### Chat View

- Add a hero header rather than a thin utility bar
- Strengthen empty state with clearer calls to action
- Improve scroll area framing

### Chat Message

- Give user and assistant messages more contrast and polish
- Make agent badges feel integrated into the design system
- Improve metadata chips for mastery and hint levels

### Chat Composer

- Integrate quick-answer actions into a more premium action tray
- Strengthen textarea styling and focus states
- Make knowledge-point selection feel native to the system

### Progress Components

- Make stat cards consistent with the workspace system
- Fix the existing `ProgressView` type issue as part of the redesign
- Improve weak/strong point list styling and scanability

### Settings Components

- Align provider cards, inputs, and buttons with the shared design system
- Keep settings readable without feeling like a developer-only form

## Data and Backend Integration

The redesign should continue to use the existing frontend data model and Python APIs:

- WebSocket events remain the basis for chat updates
- `/api/v1/progress/:learnerId` powers progress and summary cards
- existing knowledge-point structures are reused initially

No backend change is required for the first redesign pass unless a tiny compatibility fix becomes necessary.

## Technical Approach

### Styling Strategy

- Keep Tailwind utility-first styling
- Expand CSS variables in `globals.css` into a clearer theme foundation
- Prefer reusable presentational structure over introducing a large component framework

### View Composition

- Introduce a dedicated workspace-focused layout in the existing app structure
- Preserve the three current views, but make `chat` evolve into the new workspace
- Extract small UI sections only where it improves readability

### Responsiveness

- Desktop-first for the full three-column workspace
- Explicit mobile collapse behavior
- Avoid horizontal overflow and cramped side panels

## Risks and Mitigations

### Risk: large visual rewrite introduces breakage

Mitigation:

- keep data flow intact
- change presentation before changing behavior
- verify build after each major slice

### Risk: workspace becomes visually busy

Mitigation:

- keep center column dominant
- use restrained card counts on the right rail
- move deep analysis back to the Progress page

### Risk: settings and progress drift away from workspace styling

Mitigation:

- define shared tokens first
- reuse consistent card, button, and section patterns across all views

## Validation Plan

The redesign is successful when:

- the app builds successfully
- the default screen looks like a cohesive learning product
- chat remains easy to use
- progress context is visible without leaving the main workspace
- mobile layout remains usable
- the previous TypeScript build error is resolved

## Implementation Slices

Recommended execution order:

1. Theme and app shell
2. Workspace layout and sidebar
3. Chat view and composer refresh
4. Right-rail learning context cards
5. Progress page redesign
6. Settings page redesign
7. Responsive pass and build verification

## Notes

- This redesign intentionally focuses on `frontend/` while treating Python as the stable backend surface.
- If the current backend data is too sparse for a specific card, the UI should degrade gracefully rather than inventing state.
- Commit was not completed at design time because the workspace is not currently an initialized Git repository.
