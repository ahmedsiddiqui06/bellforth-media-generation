/**
 * Minimal monochrome social glyphs. lucide-react dropped brand/logo icons
 * (Facebook, LinkedIn, YouTube, X/Twitter) in the version this project
 * pins, so these are small hand-rolled substitutes -- deliberately plain
 * so they read as "monochrome icon row," matching the site's footer.
 */

type IconProps = { className?: string };

export function FacebookIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" className={className} aria-hidden="true">
      <path d="M13.5 21v-7.5h2.5l.5-3h-3V8.5c0-.87.24-1.46 1.5-1.46H16.5V4.36c-.26-.03-1.15-.11-2.19-.11-2.17 0-3.66 1.32-3.66 3.75V10.5H8v3h2.65V21h2.85Z" />
    </svg>
  );
}

export function XIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" className={className} aria-hidden="true">
      <path d="M18.244 2H21.5l-7.51 8.59L22.94 22h-6.98l-5.47-7.16L4.16 22H1l8.03-9.19L1.4 2h7.16l4.94 6.53L18.24 2Zm-1.22 18h1.93L7.06 4H5l11.02 16Z" />
    </svg>
  );
}

export function YoutubeIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" className={className} aria-hidden="true">
      <path d="M22 12s0-3.2-.41-4.72a2.78 2.78 0 0 0-1.94-1.97C18.13 5 12 5 12 5s-6.13 0-7.65.31a2.78 2.78 0 0 0-1.94 1.97C2 8.8 2 12 2 12s0 3.2.41 4.72a2.78 2.78 0 0 0 1.94 1.97C5.87 19 12 19 12 19s6.13 0 7.65-.31a2.78 2.78 0 0 0 1.94-1.97C22 15.2 22 12 22 12ZM10 15.02V8.98L15.5 12 10 15.02Z" />
    </svg>
  );
}

export function LinkedinIcon({ className }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" className={className} aria-hidden="true">
      <path d="M6.94 5a1.94 1.94 0 1 1-3.88 0 1.94 1.94 0 0 1 3.88 0ZM3.5 8.75h3.38V21H3.5V8.75Zm6.13 0h3.24v1.68h.05c.45-.85 1.56-1.75 3.21-1.75 3.43 0 4.07 2.26 4.07 5.2V21h-3.38v-5.46c0-1.3-.02-2.98-1.82-2.98-1.82 0-2.1 1.42-2.1 2.88V21H9.63V8.75Z" />
    </svg>
  );
}
