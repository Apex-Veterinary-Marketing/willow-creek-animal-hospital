// Blog posts published from GitHub issues (src/content/blog/<slug>.md) on a
// replica site whose blog pages are ported Webflow markup (src/ported/blog*.html).
//
// The live Webflow blog only has the template's placeholder posts (lorem ipsum,
// cards linking to "#"). Once a post is published from an issue:
// - blog/[slug].astro renders it in the ported post page's markup (title, date,
//   image, rich text and "Our Latest Stories" swapped for the post's own);
// - the blog listing and the "Our Latest Stories" rows show the published posts
//   instead of the placeholders. With none published, pages stay as ported.
//
// Every swap must match exactly once; if a ported page is regenerated with
// different markup the build fails here instead of shipping another post's text.
import { getImage } from "astro:assets";
import { getAllPosts, BLOG_BASE } from "./data/blog";
import { POSTS_PER_PAGE } from "./data/blogPages";
import templateHtml from "../ported/blog__id-odit-cumque.html?raw";

const LATEST_COUNT = 3;

export const esc = (s: string) =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

const fmtDate = (d: Date) =>
  d.toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric", timeZone: "UTC" });

/** Replace exactly one match of `re` (fails the build otherwise). */
function swap(html: string, re: RegExp, to: string | ((m: string, ...g: string[]) => string), what: string): string {
  const n = html.match(new RegExp(re.source, re.flags.includes("g") ? re.flags : re.flags + "g"))?.length ?? 0;
  if (n !== 1) throw new Error(`replica blog: expected 1 ${what}, found ${n}`);
  return html.replace(re, to as string);
}

type Published = { post: any; img?: string };

export async function publishedPosts(): Promise<Published[]> {
  const posts = await getAllPosts();
  return Promise.all(
    posts.map(async (post) => ({
      post,
      img: post.data.postThumbnail
        ? (await getImage({ src: post.data.postThumbnail, width: 1300, format: "jpg" })).src
        : undefined,
    })),
  );
}

function card({ post, img }: Published, current: boolean): string {
  const summary = post.data.postSummary || post.data.metaDescription || "";
  return `<div class="blog-posts-card w-dyn-item" role="listitem"><a ${current ? 'aria-current="page" ' : ""}class="blog-post-wrapper w-inline-block${current ? " w--current" : ""}" href="${BLOG_BASE}/${post.id}">${img ? `<img alt="" class="blog-post-image" loading="lazy" src="${img}"/>` : ""}<div class="card-content"><div class="blog-post-date">${fmtDate(post.data.pubDate)}</div><h2 class="blog-post-title">${esc(post.data.name)}</h2><p>${esc(summary)}</p><div class="read-more-wrap"><div class="read-more-link">Read More →</div></div></div></a></div>`;
}

/** The listing's grid: the newest published posts, or the ported placeholders while there are none. */
export async function withPublishedListing(html: string): Promise<string> {
  const posts = (await publishedPosts()).slice(0, POSTS_PER_PAGE);
  if (!posts.length) return html;
  return swap(
    html,
    /(<div class="grid-2 w-dyn-items" role="list">)[\s\S]*?(<\/div><div aria-label="List" class="w-pagination-wrapper)/,
    (_m, a, b) => a + posts.map((p) => card(p, false)).join("") + b,
    "listing grid",
  );
}

const LATEST_RE =
  /(<h2 class="display-2 text-center">Our Latest Stories<\/h2><div class="blog-posts mt-3 w-dyn-list"><div class="grid-3 w-dyn-items" role="list">)[\s\S]*?(<\/div><\/div><\/div><\/div>)/;

/** A page's "Our Latest Stories" row with the newest published posts (unchanged while there are none). */
export async function withLatestStories(html: string, currentPath: string): Promise<string> {
  if (!LATEST_RE.test(html)) return html;
  const posts = (await publishedPosts()).slice(0, LATEST_COUNT);
  if (!posts.length) return html;
  const current = currentPath.replace(/\/$/, "");
  return html.replace(LATEST_RE, (_m, a, b) => a + posts.map((p) => card(p, `${BLOG_BASE}/${p.post.id}` === current)).join("") + b);
}

/** A published post in the ported post page's markup. */
export function blogPostHtml({ post, img }: Published): string {
  const body: string = post.rendered?.html;
  if (!body) throw new Error(`blog/${post.id}: no rendered HTML`);
  let html = templateHtml;
  html = swap(html, /(<h1 class="text-center">)[^<]*(<\/h1>)/, (_m, a, b) => a + esc(post.data.name) + b, "title");
  html = swap(html, /(<div class="post-date"><div>)[^<]*(<\/div>)/, (_m, a, b) => a + fmtDate(post.data.pubDate) + b, "date");
  html = swap(
    html,
    /<div class="general-section"><div class="container w-container"><img alt="" class="blog-main-image" [^>]*\/><\/div><\/div>/,
    img
      ? `<div class="general-section"><div class="container w-container"><img alt="${esc(post.data.thumbnailAlt || "")}" class="blog-main-image" loading="lazy" src="${img}"/></div></div>`
      : "",
    "post image",
  );
  html = swap(
    html,
    /(<div class="content-rt w-richtext">)[\s\S]*?(<\/div><\/div><\/div><div class="filled-section main-soft">)/,
    (_m, a, b) => a + body + b,
    "post body",
  );
  return html;
}
