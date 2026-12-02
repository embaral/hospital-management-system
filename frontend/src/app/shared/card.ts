import { Component, booleanAttribute, input } from '@angular/core';

// White box used for every section of a page.
// Optional title with a count badge, a subtitle slot and an actions slot on the right.
// Add `flush` when the content should go edge to edge (like a table).
//   <app-card title="Prescriptions">
//     <button cardActions ...>Prescribe</button>
//     ...
//   </app-card>
@Component({
  selector: 'app-card',
  template: `
    @if (title()) {
      <header>
        <div>
          <h2>
            {{ title() }}
            @if (badge() !== null) {
              <span class="badge">{{ badge() }}</span>
            }
          </h2>
          <ng-content select="[cardSubtitle]" />
        </div>
        <ng-content select="[cardActions]" />
      </header>
    }
    <div class="body" [class.flush]="flush()">
      <ng-content />
    </div>
  `,
  styles: `
    :host {
      display: block;
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow-card);
      overflow: hidden;
    }

    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: var(--card-padding) var(--card-padding) 16px;
    }

    h2 {
      display: flex;
      align-items: center;
      gap: 10px;
      margin: 0;
      font-size: 18px;
      font-weight: 700;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 28px;
      height: 28px;
      padding: 0 8px;
      box-sizing: border-box;
      border-radius: 999px;
      background: var(--color-accent-soft);
      color: var(--color-accent);
      font-size: 13px;
      font-weight: 600;
    }

    .body {
      padding: 0 var(--card-padding) var(--card-padding);
    }

    // no title: the content starts at the top padding
    :host > .body:first-child:not(.flush) {
      padding-top: var(--card-padding);
    }

    // content that goes edge to edge, like a table
    .body.flush {
      padding: 0;
    }
  `,
})
export class Card {
  readonly title = input('');
  readonly badge = input<number | null>(null);
  readonly flush = input(false, { transform: booleanAttribute });
}
