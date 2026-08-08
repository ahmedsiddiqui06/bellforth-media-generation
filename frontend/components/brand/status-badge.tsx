import { Badge } from "@/components/ui/badge";
import type { PostStatus } from "@/lib/types";

const STATUS_CONFIG: Record<PostStatus, { label: string; variant: "secondary" | "success" | "destructive" | "navy" }> = {
  draft: { label: "Draft", variant: "secondary" },
  approved: { label: "Approved", variant: "success" },
  rejected: { label: "Rejected", variant: "destructive" },
  published: { label: "Published", variant: "navy" },
};

export function StatusBadge({ status }: { status: PostStatus }) {
  const config = STATUS_CONFIG[status];
  return <Badge variant={config.variant}>{config.label}</Badge>;
}
