// W1256 - THE CENSUS'S READING: where a page shows an object as String() turns it, "[object Object]".
//
// The organism's Anatomy tab printed "domains.religion = [object Object]" (also science and education) on the live
// site, and its rendered test passed over it: nothing read the page for that text. vitest.setup.ts reads every
// rendered test's page with this after the test and before the page is cleared, and fails the test that shows it.
// It looks where a person reads: the page's text, the value of a field, and the attributes read on hover or aloud
// (title, aria-label, placeholder, alt). Each place found is named by its element's test id, or its tag.

export const OBJECT_TEXT = '[object Object]';
const READ_ATTRIBUTES = ['title', 'aria-label', 'placeholder', 'alt'] as const;

const named = (el: Element): string => {
  const id = el.getAttribute('data-testid');
  return id ? `[data-testid="${id}"]` : `<${el.tagName.toLowerCase()}>`;
};

export function objectTextIn(root: ParentNode | null | undefined): string[] {
  if (!root) return [];
  const found: string[] = [];
  const elements = Array.from(root.querySelectorAll('*'));
  for (const el of elements) {
    for (const node of Array.from(el.childNodes)) {
      const text = node.nodeType === 3 ? node.textContent ?? '' : '';
      if (text.includes(OBJECT_TEXT)) found.push(`the text of ${named(el)}: "${text.trim()}"`);
    }
    for (const a of READ_ATTRIBUTES) {
      const v = el.getAttribute(a);
      if (v && v.includes(OBJECT_TEXT)) found.push(`the ${a} of ${named(el)}: "${v}"`);
    }
    const field = el as Partial<HTMLInputElement>;
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName) && typeof field.value === 'string'
        && field.value.includes(OBJECT_TEXT)) {
      found.push(`the value of ${named(el)}: "${field.value}"`);
    }
  }
  //  text split across nodes ("[object " in one, "Object]" in the next) is still on the page
  const all = (root as Node).textContent ?? '';
  if (found.length === 0 && all.includes(OBJECT_TEXT)) found.push('the page\'s text');
  return found;
}
