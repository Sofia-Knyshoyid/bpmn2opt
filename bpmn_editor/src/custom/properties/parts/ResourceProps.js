import { html } from 'htm/preact';
import { useService } from 'bpmn-js-properties-panel';

export function ResourceField(props) {
  var element = props.element;
  var id = props.id;

  var modeling = useService('modeling');
  var translate = useService('translate');

  var competencies = [];
  if (window.getAllCompetencies) {
    competencies = window.getAllCompetencies();
  }

  // resourceCompetencies хранится как строка: "doctor:1,nurse:2"
  function parseMap() {
    var map = {};
    var raw = element.businessObject.resourceCompetencies || '';
    var parts = String(raw).split(',');
    for (var i = 0; i < parts.length; i++) {
      var p = parts[i].trim();
      if (!p) continue;
      var pair = p.split(':');
      var key = (pair[0] || '').trim();
      var num = parseInt(pair[1], 10);
      if (key) {
        map[key] = isNaN(num) ? 0 : num;
      }
    }
    return map;
  }

  function saveMap(map) {
    var parts = [];
    for (var key in map) {
      if (map.hasOwnProperty(key)) {
        parts.push(key + ':' + map[key]);
      }
    }
    modeling.updateProperties(element, {
      resourceCompetencies: parts.join(',')
    });
  }

  if (!competencies.length) {
    return html`
      <div style="padding: 8px 0; font-size: 13px; color: #666;">
        ${translate('No competencies yet. Click "Update resources" first.')}
      </div>
    `;
  }

  var map = parseMap();

  function onChange(comp, value) {
    var n = parseInt(value, 10);
    if (isNaN(n) || n < 0) n = 0;
    map[comp] = n;
    saveMap(map);
  }

  return html`
    <div style="padding: 4px 0;">
      <div style="font-size: 13px; margin-bottom: 8px; font-weight: 600;">
        ${translate('Resource Competencies')}
      </div>
      ${competencies.map(function (comp) {
        var val = map[comp] != null ? map[comp] : 0;
        return html`
          <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 6px;">
            <label style="min-width: 110px; font-size: 13px;">${comp}</label>
            <input
              type="number"
              min="0"
              step="1"
              value=${val}
              style="width: 80px; padding: 4px 6px;"
              onInput=${function (e) {
                onChange(comp, e.target.value);
              }}
            />
          </div>
        `;
      })}
    </div>
  `;
}