import { html } from 'htm/preact';
import { useService } from 'bpmn-js-properties-panel';

var REL_OPS = ['=', '!=', '<', '<=', '>', '>='];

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
    save(data);
  }

  function removeInGroup(index, cIndex) {
    data.items[index].conditions.splice(cIndex, 1);
    if (data.items[index].conditions.length === 0) {
      data.items[index].conditions.push(emptyRelational());
    }
    save(data);
  }

  function renderAtomic(cond, onField, onRemove) {
    if (cond.type === 'set') {
      return html`
        <div class="cond-row">
          <input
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
            placeholder="el1 el2 el3 ..."
            value=${cond.values || ''}
            onInput=${function (e) { onField('values', e.target.value); }}
            style="flex: 1;"
          />
          <button type="button" onClick=${onRemove}>x</button>
        </div>
      `;
    }

    // relational
    return html`
      <div class="cond-row">
        <input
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
          placeholder="value"
          value=${cond.value || ''}
          onInput=${function (e) { onField('value', e.target.value); }}
        />
        <button type="button" onClick=${onRemove}>x</button>
      </div>
    `;
  }

  return html`
    <div class="conditions-editor">
      <div class="cond-main">
        <label>${translate('Main relation')}</label>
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
                <label>Group</label>
                <select
                  value=${item.op || 'AND'}
                  onChange=${function (e) { updateGroupOp(index, e.target.value); }}
                >
                  <option value="AND">AND</option>
                  <option value="OR">OR</option>
                </select>
                <button type="button" onClick=${function () { removeItem(index); }}>Remove group</button>
              </div>

              ${(item.conditions || []).map(function (c, cIndex) {
                return renderAtomic(
                  c,
                  function (field, value) { updateInGroup(index, cIndex, field, value); },
                  function () { removeInGroup(index, cIndex); }
                );
              })}

              <div class="cond-actions">
                <button type="button" onClick=${function () { addInGroup(index, 'rel'); }}>
                  + condition (relational)
                </button>
                <button type="button" onClick=${function () { addInGroup(index, 'set'); }}>
                  + condition (set)
                </button>
              </div>
            </div>
          `;
        }

        // top-level atomic
        return html`
          <div class="cond-item" key=${'i-' + index}>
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
        For opening XOR: all outgoing flows except one must have at least one condition.
        The remaining one is the default (no condition).
      </p>
    </div>
  `;
}