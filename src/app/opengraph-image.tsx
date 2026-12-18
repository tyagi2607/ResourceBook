import { ImageResponse } from "next/og";
import { SITE_NAME, SITE_TAGLINE } from "@/lib/site";

export const alt = `${SITE_NAME} — ${SITE_TAGLINE}`;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

/** Default social share card for routes without a more specific OG image. */
export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "64px 72px",
          background: "linear-gradient(145deg, #fafaf9 0%, #f5f0e6 48%, #efe2c4 100%)",
          color: "#18181b",
          fontFamily: "Georgia, 'Times New Roman', serif",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 16,
            fontSize: 28,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "#854d0e",
            fontFamily: "system-ui, sans-serif",
            fontWeight: 700,
          }}
        >
          <div
            style={{
              width: 48,
              height: 48,
              borderRadius: 999,
              background: "linear-gradient(135deg, #fde047, #a16207)",
              border: "2px solid #713f12",
            }}
          />
          {SITE_NAME}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 18, maxWidth: 900 }}>
          <div style={{ fontSize: 64, lineHeight: 1.05, fontWeight: 700 }}>{SITE_TAGLINE}</div>
          <div
            style={{
              fontSize: 28,
              lineHeight: 1.35,
              color: "#52525b",
              fontFamily: "system-ui, sans-serif",
              maxWidth: 820,
            }}
          >
            Gold hub first: physical metal, mining companies, and the macro story — written for
            investors who are new to the space.
          </div>
        </div>

        <div
          style={{
            display: "flex",
            fontSize: 22,
            color: "#71717a",
            fontFamily: "system-ui, sans-serif",
          }}
        >
          Gold live · other commodities coming next
        </div>
      </div>
    ),
    { ...size },
  );
}
