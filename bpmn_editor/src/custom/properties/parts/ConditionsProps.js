import { html } from 'htm/preact';
import { useService } from 'bpmn-js-properties-panel';

var REL_OPS = ['=', '!=', '<', '<=', '>', '>='];
var NUMERIC_OPS = { '<': true, '<=': true, '>': true, '>=': true };

function emptyRelational() {
  return { type: 'relational', param: '', op: '=', value: '' };
}

function emptySet() {
  return { type: 'set', param: '', mode: 'in', values: '' };
}

function emptyGroup() {
  return {
    type: 'group',
    op: 'AND',
    conditions: [emptyRelational()]
  };
}

function emptyData() {
  return {
    mainOp: 'OR',
    items: []
  };
}

function parseData(raw) {
  if (!raw) return emptyData();
  try {
    var data = JSON.parse(raw);
    if (!data.items) data.items = [];
    if (!data.mainOp) data.mainOp = 'OR';
    return data;
  } catch (e) {
    return emptyData();
  }
}

export function ConditionsField(props) {
  var element = props.element;
  var modeling = useService('modeling');
  var translate = useService('translate');

  var data = parseData(element.businessObject.sorConditions);

  function save(next) {
    if (!next.items || next.items.length === 0) {
      modeling.updateProperties(element, {
        sorConditions: undefined
      });
      return;
    }
    modeling.updateProperties(element, {
      sorConditions: JSON.stringify(next)
    });
  }

  function updateMainOp(op) {
    data.mainOp = op;
    save(data);
  }

  function addCondition() {
    data.items.push(emptyRelational());
    save(data);
  }

  function addSetCondition() {
    data.items.push(emptySet());
    save(data);
  }

  function addGroup() {
    data.items.push(emptyGroup());
    save(data);
  }

  function removeItem(index) {
    data.items.splice(index, 1);
    save(data);
  }

  function updateItem(index, field, value) {
    data.items[index][field] = value;

    // если сменили оператор на числовой — чистим нечисловое value
    if (field === 'op' && NUMERIC_OPS[value]) {
      var v = data.items[index].value;
      if (v !== '' && isNaN(Number(v))) {
        data.items[index].value = '';
      }
    }

    save(data);
  }

  function updateGroupOp(index, op) {
    data.items[index].op = op;
    save(data);
  }

  function addInGroup(index, kind) {
    if (kind === 'set') {
      data.items[index].conditions.push(emptySet());
    } else {
      data.items[index].conditions.push(emptyRelational());
    }
    save(data);
  }

  function updateInGroup(index, cIndex, field, value) {
    data.items[index].conditions[cIndex][field] = value;

    if (field === 'op' && NUMERIC_OPS[value]) {
      var v = data.items[index].conditions[cIndex].value;
      if (v !== '' && isNaN(Number(v))) {
        data.items[index].conditions[cIndex].value = '';
      }
    }

    save(data);
  }

  function removeInGroup(index, cIndex) {
    data.items[index].conditions.splice(cIndex, 1);
    if (data.items[index].conditions.length === 0) {
      data.items[index].conditions.push(emptyRelational());
    }
    save(data);
  }

  function onValueInput(cond, onField, e) {
    var value = e.target.value;
    if (NUMERIC_OPS[cond.op]) {
      // разрешаем только числа и точку/минус при вводе
      if (value !== '' && value !== '-' && value !== '.' && value !== '-.' && isNaN(Number(value))) {
        return;
      }
    }
    onField('value', value);
  }

  function renderAtomic(cond, onField, onRemove) {
    if (cond.type === 'set') {
      return html`
        <div class="cond-row">
          <input
            class="cond-param"
            placeholder="parameter"
            value=${cond.param || ''}
            onInput=${function (e) { onField('param', e.target.value); }}
          />
          <select
            value=${cond.mode || 'in'}
            onChange=${function (e) { onField('mode', e.target.value); }}
          >
            <option value="in">in</option>
            <option value="not in">not in</option>
          </select>
          <input
            class="cond-values"
            placeholder="el1 el2 el3 ..."
            value=${cond.values || ''}
            onInput=${function (e) { onField('values', e.target.value); }}
          />
          <button type="button" class="cond-x" onClick=${onRemove}>x</button>
        </div>
      `;
    }

    var isNumeric = !!NUMERIC_OPS[cond.op];

    return html`
      <div class="cond-row">
        <input
          class="cond-param"
          placeholder="parameter"
          value=${cond.param || ''}
          onInput=${function (e) { onField('param', e.target.value); }}
        />
        <select
          value=${cond.op || '='}
          onChange=${function (e) { onField('op', e.target.value); }}
        >
          ${REL_OPS.map(function (op) {
            return html`<option value=${op}>${op}</option>`;
          })}
        </select>
        <input
          class="cond-value"
          placeholder=${isNumeric ? 'number' : 'value'}
          type=${isNumeric ? 'number' : 'text'}
          step="any"
          value=${cond.value || ''}
          onInput=${function (e) { onValueInput(cond, onField, e); }}
        />
        <button type="button" class="cond-x" onClick=${onRemove}>x</button>
      </div>
    `;
  }

  return html`
    <div class="conditions-editor">
      <div class="cond-main">
        <span class="cond-label">${translate('Main relation')}</span>
        <select
          value=${data.mainOp}
          onChange=${function (e) { updateMainOp(e.target.value); }}
        >
          <option value="OR">OR</option>
          <option value="AND">AND</option>
        </select>
      </div>

      ${data.items.map(function (item, index) {
        if (item.type === 'group') {
          return html`
            <div class="cond-group" key=${'g-' + index}>
              <div class="cond-group-head">
                <span class="cond-group-title">Group #${index + 1}</span>
                <select
                  value=${item.op || 'AND'}
                  onChange=${function (e) { updateGroupOp(index, e.target.value); }}
                >
                  <option value="AND">AND</option>
                  <option value="OR">OR</option>
                </select>
                <button type="button" class="cond-remove-group" onClick=${function () { removeItem(index); }}>
                  Remove group
                </button>
              </div>

              <div class="cond-group-body">
                ${(item.conditions || []).map(function (c, cIndex) {
                  return html`
                    <div class="cond-group-item" key=${'gc-' + cIndex}>
                      ${renderAtomic(
                        c,
                        function (field, value) { updateInGroup(index, cIndex, field, value); },
                        function () { removeInGroup(index, cIndex); }
                      )}
                    </div>
                  `;
                })}
              </div>

              <div class="cond-actions inner">
                <button type="button" onClick=${function () { addInGroup(index, 'rel'); }}>
                  + relational
                </button>
                <button type="button" onClick=${function () { addInGroup(index, 'set'); }}>
                  + set
                </button>
              </div>
            </div>
          `;
        }

        return html`
          <div class="cond-item" key=${'i-' + index}>
            <div class="cond-item-badge">Condition #${index + 1}</div>
            ${renderAtomic(
              item,
              function (field, value) { updateItem(index, field, value); },
              function () { removeItem(index); }
            )}
          </div>
        `;
      })}

      <div class="cond-actions">
        <button type="button" onClick=${addCondition}>+ condition (relational)</button>
        <button type="button" onClick=${addSetCondition}>+ condition (set)</button>
        <button type="button" onClick=${addGroup}>+ Add group</button>
      </div>

      <p class="cond-hint">
        Opening XOR: all outgoing flows except one need a condition.
        The one without condition is the default branch.
      </p>
    </div>
  `;
}