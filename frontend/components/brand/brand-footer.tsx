import { FacebookIcon, LinkedinIcon, XIcon, YoutubeIcon } from "./social-icons";

const FOOTER_COLUMNS: { heading: string; links: string[] }[] = [
  { heading: "Contact Us", links: ["Get in Touch", "Support", "Locations"] },
  {
    heading: "What We Offer",
    links: ["Asset Management", "Technology Enablement", "Consulting"],
  },
  { heading: "Who We Serve", links: ["Enterprise", "Mid-Market", "Public Sector"] },
  { heading: "Insights", links: ["Articles", "Reports", "Webinars"] },
  { heading: "About Bellforth", links: ["Our Story", "Careers", "Newsroom"] },
];

const SOCIAL_LINKS: { icon: React.ComponentType<{ className?: string }>; label: string }[] = [
  { icon: FacebookIcon, label: "Facebook" },
  { icon: XIcon, label: "Twitter" },
  { icon: YoutubeIcon, label: "YouTube" },
  { icon: LinkedinIcon, label: "LinkedIn" },
];

/**
 * Site footer: pale lavender background, multi-column link groups, a
 * monochrome social row, and a copyright line -- mirroring the Bellforth
 * site's footer structure.
 */
export function BrandFooter() {
  return (
    <footer className="w-full bg-brand-bg">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid grid-cols-2 gap-8 sm:grid-cols-3 lg:grid-cols-5">
          {FOOTER_COLUMNS.map((col) => (
            <div key={col.heading}>
              <h3 className="mb-3 text-sm font-bold text-foreground">{col.heading}</h3>
              <ul className="space-y-2">
                {col.links.map((link) => (
                  <li key={link}>
                    <a
                      href="#"
                      className="text-sm text-foreground/70 transition-colors hover:text-foreground"
                    >
                      {link}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="mt-10 flex flex-col items-center gap-6 border-t border-border pt-8">
          <div className="flex items-center gap-4">
            {SOCIAL_LINKS.map(({ icon: Icon, label }) => (
              <a
                key={label}
                href="#"
                aria-label={label}
                className="flex h-8 w-8 items-center justify-center rounded-full text-foreground/70 transition-colors hover:bg-white hover:text-foreground"
              >
                <Icon className="h-4 w-4" />
              </a>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-xs text-foreground/70">
            <a href="#" className="hover:text-foreground">
              Terms
            </a>
            <span aria-hidden="true">|</span>
            <a href="#" className="hover:text-foreground">
              Web Accessibility Statement
            </a>
            <span aria-hidden="true">|</span>
            <a href="#" className="hover:text-foreground">
              Privacy
            </a>
          </div>

          <p className="text-xs text-foreground/60">Copyright © 2025 Bellforth</p>
        </div>
      </div>
    </footer>
  );
}
