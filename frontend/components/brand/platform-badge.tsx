import { Badge } from "@/components/ui/badge";

const PLATFORM_LABELS: Record<string, string> = {
  linkedin: "LinkedIn",
  twitter: "X / Twitter",
  facebook: "Facebook",
  rss: "RSS",
};

/** Small badge for a platform value ("linkedin" | "twitter" | "facebook" | ...). */
export function PlatformBadge({ platform }: { platform: string }) {
  return <Badge variant="navy">{PLATFORM_LABELS[platform] ?? platform}</Badge>;
}
