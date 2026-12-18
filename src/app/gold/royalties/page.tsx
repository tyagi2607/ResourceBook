/**
 * Old royalties screener URL. Royalty & Streaming now lives as a tab on
 * `/gold/companies?tier=royalty`, same as the other Lassonde tabs.
 * Keep this route as a redirect so old bookmarks still work.
 */

import { redirect } from "next/navigation";

export default function GoldRoyaltiesRedirectPage() {
  redirect("/gold/companies?tier=royalty");
}
