const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

const html = fs.readFileSync('www/index.html', 'utf8');
const parserStart = html.indexOf('    function parseSheetRows(');
const parserEnd = html.indexOf('    function saveOcrApiConfig(', parserStart);
assert.notEqual(parserStart, -1, 'parseSheetRows must exist in the scanner');
assert.notEqual(parserEnd, -1, 'could not isolate the scanner parser');

const context = {
  fixCodeToken: value => String(value).replace(/[^0-9]/g, '')
};
vm.runInNewContext(
  `${html.slice(parserStart, parserEnd)}\nthis.parseSheetRows = parseSheetRows;`,
  context
);

function word(text, x0, x1) {
  return { text, bbox: { x0, x1, y0: 100, y1: 120 } };
}

test('keeps the first description word attached to the pieces count', () => {
  const [row] = context.parseSheetRows([
    word('123456', 50, 100),
    word('3', 140, 155),
    word('24QUESO', 170, 245),
    word('CREMOSO', 250, 325)
  ], 1000);

  assert.equal(row.cells['Cantidad'], '3');
  assert.equal(row.cells['Piezas'], '24');
  assert.equal(row.cells['Detalle'], 'QUESO CREMOSO');
});

test('does not split a description beginning with a digit when no quantity was read', () => {
  const [row] = context.parseSheetRows([
    word('123456', 50, 100),
    word('7UP', 140, 190)
  ], 1000);

  assert.equal(row.cells['Detalle'], '7UP');
});
