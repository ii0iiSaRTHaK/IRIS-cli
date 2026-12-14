# Frontend and GSAP reference

Use the actual project framework and installed dependencies. Inspect existing components, design tokens, and responsive behavior before editing. Prefer accessible HTML controls, visible keyboard focus, reduced-motion support, and a real browser check at desktop and mobile widths.

## GSAP

- Use GSAP for purposeful, interruptible UI motion; keep core state and interaction usable when animation is disabled.
- `gsap.to()` animates from the current state to the supplied properties; `gsap.from()` animates from supplied values into the current state. Scope selectors to the component and clean up animations when the component unmounts.
- For scroll-bound motion, use ScrollTrigger only when scroll position is part of the interaction. Avoid pinning content that should remain readable on small screens.
- For React integrations, prefer the documented GSAP React hook so animations are scoped and reverted with the component lifecycle.
- Respect `prefers-reduced-motion`; don't use motion to hide required content or to delay a primary action.

## Sources

- [GSAP documentation](https://gsap.com/docs/v3/)
- [GSAP React guide](https://gsap.com/resources/React/)
- [ScrollTrigger documentation](https://gsap.com/docs/v3/Plugins/ScrollTrigger/)
- [MDN: `prefers-reduced-motion`](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion)
