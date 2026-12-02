// Small helpers so the tests use the page like a user: type, click, pick an option.
import { ComponentFixture } from '@angular/core/testing';

export function typeInto(fixture: ComponentFixture<unknown>, selector: string, value: string) {
  const input = fixture.nativeElement.querySelector(selector) as HTMLInputElement;
  input.value = value;
  input.dispatchEvent(new Event('input'));
}

// buttons and choice labels, found by their text; also looks in dialogs (they render outside the component)
export function clickText(text: string) {
  const elements = Array.from(document.querySelectorAll<HTMLElement>('button, label'));
  const element = elements.find((el) => el.textContent?.trim() === text);
  if (!element) {
    throw new Error(`Nothing to click with the text "${text}"`);
  }
  element.click();
}
