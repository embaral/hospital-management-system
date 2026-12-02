import { Component, computed, input } from '@angular/core';

import { ICONS, IconName } from './icons';

// <app-icon name="add" /> - takes the text color and size around it.
// Inside a Material button add the matButtonIcon attribute so it sits before the label.
@Component({
  selector: 'app-icon',
  template: `
    <svg viewBox="0 -960 960 960" aria-hidden="true">
      <path [attr.d]="path()" />
    </svg>
  `,
  styles: `
    :host {
      display: inline-flex;
      width: 1.25em;
      height: 1.25em;
      flex-shrink: 0;
    }

    svg {
      width: 100%;
      height: 100%;
      fill: currentColor;
    }
  `,
})
export class Icon {
  readonly name = input.required<IconName>();
  readonly path = computed(() => ICONS[this.name()]);
}
