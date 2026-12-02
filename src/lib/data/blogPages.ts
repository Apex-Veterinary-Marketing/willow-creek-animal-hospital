import { getAllPosts, BLOG_BASE } from "./blog";

/** Posts per blog list page — the live Webflow list shows 2. */
export const POSTS_PER_PAGE = 2;

export const blogPageHref = (n: number) => (n <= 1 ? BLOG_BASE : `${BLOG_BASE}/page/${n}`);

export async function getBlogPage(n: number) {
  const all = await getAllPosts();
  const pages = Math.max(1, Math.ceil(all.length / POSTS_PER_PAGE));
  return {
    posts: all.slice((n - 1) * POSTS_PER_PAGE, n * POSTS_PER_PAGE),
    pages,
    prevHref: n > 1 ? blogPageHref(n - 1) : undefined,
    nextHref: n < pages ? blogPageHref(n + 1) : undefined,
  };
}
