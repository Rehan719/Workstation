// W1256 - a value of any shape, said so a person can read it (components/ValueView.tsx).
//
// The organism's Anatomy tab printed "domains.religion = [object Object]": String() of a setting that holds settings
// of its own. ValueView shows a record as one line per name and a list as its items, nested as deep as the value
// goes; valueText says the same in one line, for a sentence, a title or a field. Each is held here on made-up values.
import { render, screen, within } from '@testing-library/react';
import React from 'react';
import { describe, expect, it } from 'vitest';

import { ValueView, isPlainValue, valueText } from './ValueView';

describe('ValueView and valueText, a value of any shape said readably', () => {
  it('says a plain value as itself, and a missing one as not set', () => {
    expect(valueText('W1256 made up')).toBe('W1256 made up');
    expect(valueText(42)).toBe('42');
    expect(valueText(false)).toBe('false');
    expect(valueText(null)).toBe('not set');
    expect(valueText(undefined)).toBe('not set');
    expect(isPlainValue('x') && isPlainValue(1) && isPlainValue(true) && isPlainValue(null)).toBe(true);
    expect(isPlainValue({ a: 1 }) || isPlainValue([1])).toBe(false);
  });

  it('says a record and a list in one line, nested values in brackets, and never "[object Object]"', () => {
    expect(valueText({ enabled: true, priority: 'high' })).toBe('enabled: true; priority: high');
    expect(valueText({ religion: { enabled: true, priority: 'high' }, science: { enabled: false } }))
      .toBe('religion: (enabled: true; priority: high); science: (enabled: false)');
    expect(valueText(['a', 2, { k: 'v' }])).toBe('a, 2, (k: v)');
    expect(valueText([])).toBe('none');
    expect(valueText({})).toBe('nothing set');
    for (const v of [{ a: { b: { c: 1 } } }, [[1, [2]]], { list: [{ x: 1 }] }]) {
      expect(valueText(v)).not.toContain('[object Object]');
    }
  });

  it('draws a record as a nested list, each name with its value', () => {
    const { container } = render(<ValueView value={{ religion: { enabled: true, priority: 'high' }, weights: [0.4, 0.35] }} />);
    expect(container.textContent).not.toContain('[object Object]');
    const lists = screen.getAllByTestId('value-list');
    expect(lists).toHaveLength(3);
    const outer = lists[0];
    const items = Array.from(outer.children).map(li => li.firstChild?.textContent);
    expect(items).toEqual(['religion: ', 'weights: ']);
    const religion = within(outer.children[0] as HTMLElement).getByTestId('value-list');
    expect(Array.from(religion.children).map(li => li.textContent)).toEqual(['enabled: true', 'priority: high']);
    const weights = within(outer.children[1] as HTMLElement).getByTestId('value-list');
    expect(Array.from(weights.children).map(li => li.textContent)).toEqual(['0.4', '0.35']);
  });

  it('says a plain value, an empty one, an empty record and an empty list in words, with no list drawn', () => {
    const { container, rerender } = render(<ValueView value="W1256 made up" />);
    expect(container.textContent).toBe('W1256 made up');
    rerender(<ValueView value="" />);
    expect(container.textContent).toBe('empty');
    rerender(<ValueView value={{}} />);
    expect(container.textContent).toBe('nothing set');
    rerender(<ValueView value={[]} />);
    expect(container.textContent).toBe('none');
    expect(screen.queryByTestId('value-list')).toBeNull();
  });
});
