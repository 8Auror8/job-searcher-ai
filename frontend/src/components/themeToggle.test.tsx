import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it } from 'vitest';
import { ThemeToggle } from './themeToggle';

const root = document.documentElement;

afterEach(() => {
  root.classList.remove('dark');
  localStorage.clear();
});

it('switches the theme and remembers the choice', async () => {
  render(<ThemeToggle />);
  await userEvent.click(screen.getByRole('button', { name: 'Modo oscuro' }));
  expect(root).toHaveClass('dark');
  expect(localStorage.getItem('theme')).toBe('dark');

  await userEvent.click(screen.getByRole('button', { name: 'Modo claro' }));
  expect(root).not.toHaveClass('dark');
  expect(localStorage.getItem('theme')).toBe('light');
});

it('starts from the theme already applied to the page', () => {
  root.classList.add('dark');
  render(<ThemeToggle />);
  expect(screen.getByRole('button', { name: 'Modo claro' })).toBeVisible();
});
