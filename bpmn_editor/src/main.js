import BpmnModeler from 'bpmn-js/lib/Modeler';
import {
  BpmnPropertiesPanelModule,
  BpmnPropertiesProviderModule
} from 'bpmn-js-properties-panel';

import CustomPaletteProvider from './custom/CustomPaletteProvider';
import SorPropertiesProvider from './custom/properties/SorPropertiesProvider';
import CustomContextPadProvider from './custom/CustomContextPadProvider';
import sorModdle from './custom/sor.json';

import 'bpmn-js/dist/assets/diagram-js.css';
import 'bpmn-js/dist/assets/bpmn-js.css';
import 'bpmn-js/dist/assets/bpmn-font/css/bpmn-embedded.css';
import '@bpmn-io/properties-panel/assets/properties-panel.css';
import './app.css';

// list of resources (instances)
// stored in memory and in localStorage
var resourcesData = {
  resources: []
};

try {
  var saved = localStorage.getItem('sor_resources');
  if (saved) {
    resourcesData = JSON.parse(saved);
  }
} catch (e) {
  console.error(e);
}

// so that the properties panel can read the resources
window.getResourcesData = function () {
  return resourcesData;
};

window.getAllCompetencies = function () {
  var set = {};
  var list = resourcesData.resources || [];
  for (var i = 0; i < list.length; i++) {
    var comps = list[i].competencies || [];
    for (var j = 0; j < comps.length; j++) {
      if (comps[j]) {
        set[comps[j]] = true;
      }
    }
  }
  return Object.keys(set).sort();
};

var emptyXML = `<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
                  xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI"
                  xmlns:dc="http://www.omg.org/spec/DD/20100524/DC"
                  xmlns:sor="https://sor-project.org/schema"
                  id="Definitions_1"
                  targetNamespace="http://bpmn.io/schema/bpmn">
  <bpmn:process id="Process_1" isExecutable="false">
    <bpmn:startEvent id="StartEvent_1"/>
  </bpmn:process>
  <bpmndi:BPMNDiagram id="BPMNDiagram_1">
    <bpmndi:BPMNPlane id="BPMNPlane_1" bpmnElement="Process_1">
      <bpmndi:BPMNShape id="_BPMNShape_StartEvent_2" bpmnElement="StartEvent_1">
        <dc:Bounds x="180" y="160" width="36" height="36"/>
      </bpmndi:BPMNShape>
    </bpmndi:BPMNPlane>
  </bpmndi:BPMNDiagram>
</bpmn:definitions>`;

var modeler = new BpmnModeler({
  container: '#canvas',
  propertiesPanel: {
    parent: '#properties'
  },
  additionalModules: [
    BpmnPropertiesPanelModule,
    BpmnPropertiesProviderModule,
    {
      // palette replaced, context pad is extended
      __init__: ['paletteProvider', 'customContextPad', 'sorPropertiesProvider'],
      paletteProvider: ['type', CustomPaletteProvider],
      customContextPad: ['type', CustomContextPadProvider],
      sorPropertiesProvider: ['type', SorPropertiesProvider]
    }
  ],
  moddleExtensions: {
    sor: sorModdle
  }
});

// Element types allowed in this editor
// needed for bpmn file upload validation
var ALLOWED_ELEMENT_TYPES = {
  'bpmn:Process': true,
  'bpmn:StartEvent': true,
  'bpmn:EndEvent': true,
  'bpmn:Task': true,
  'bpmn:ExclusiveGateway': true,
  'bpmn:ParallelGateway': true,
  'bpmn:IntermediateCatchEvent': true,
  'bpmn:DataObjectReference': true,
  'bpmn:DataObject': true,
  'bpmn:SequenceFlow': true,
  'bpmn:DataInputAssociation': true,
  'bpmn:DataOutputAssociation': true,
  'label': true
};



// Defaults for newly created Tasks: duration=1, cost=1
modeler.on('commandStack.shape.create.executed', function (e) {
  try {
    var context = e.context;
    var shape = context.shape;
    if (!shape) return;

    if (shape.type === 'bpmn:Task') {
      var bo = shape.businessObject;
      var updates = {};
      if (bo.duration == null || bo.duration === '') {
        updates.duration = '1';
      }
      if (bo.cost == null || bo.cost === '') {
        updates.cost = '1';
      }
      if (Object.keys(updates).length) {
        modeler.get('modeling').updateProperties(shape, updates);
      }
    }

    if (shape.type === 'bpmn:IntermediateCatchEvent') {
      var bo2 = shape.businessObject;
      if (bo2.timerValue == null || bo2.timerValue === '') {
        modeler.get('modeling').updateProperties(shape, { timerValue: '0' });
      }
    }
  } catch (err) {
    console.warn(err);
  }
});



// checking requirements: start/end events, XORs, task properties, resources defined

function getElements(type) {
  var registry = modeler.get('elementRegistry');
  return registry.filter(function (el) {
    return el.type === type;
  });
}


function hasResourceCompetencies(bo) {
  if (!bo.resourceCompetencies) {
    return false;
  }
  // format: doctor:1,nurse:0
  var parts = String(bo.resourceCompetencies).split(',');
  for (var i = 0; i < parts.length; i++) {
    var p = parts[i].trim();
    if (!p) continue;
    var pair = p.split(':');
    var num = parseInt(pair[1], 10);
    if (!isNaN(num) && num > 0) {
      return true;
    }
  }
  return false;
}


// does the flow have at least one condition
function flowHasCondition(flow) {
  var bo = flow.businessObject;
  if (!bo) return false;

  // our field sorConditions (JSON)
  if (bo.sorConditions) {
    try {
      var data = JSON.parse(bo.sorConditions);
      if (data && data.items && data.items.length > 0) {
        return true;
      }
    } catch (e) {}
  }

  // regular BPMN conditionExpression
  if (bo.conditionExpression && bo.conditionExpression.body) {
    return true;
  }

  return false;
}

function checkModel() {
  var starts = getElements('bpmn:StartEvent');
  var startOk = starts.length === 1;

  var ends = getElements('bpmn:EndEvent');
  var endOk = ends.length === 1;

  var xors = getElements('bpmn:ExclusiveGateway');
  var openingOk = true;
  var closingOk = true;
  var incomingOk = true;

  for (var i = 0; i < xors.length; i++) {
    var xor = xors[i];
    var outgoing = xor.outgoing || [];
    var incoming = xor.incoming || [];

    // closing XOR: 1 out -> without condition
    if (outgoing.length === 1) {
      if (flowHasCondition(outgoing[0])) {
        closingOk = false;
      }
    }

    // opening XOR: 2+ outs
    // exactly one without condition, others with condition
    if (outgoing.length >= 2) {
      var withCond = 0;
      var withoutCond = 0;

      for (var j = 0; j < outgoing.length; j++) {
        if (flowHasCondition(outgoing[j])) {
          withCond++;
        } else {
          withoutCond++;
        }
      }

      if (withoutCond !== 1 || withCond !== outgoing.length - 1) {
        openingOk = false;
      }
    }


    // incoming flows to XOR:
    // if the source has exactly 1 outgoing flow,
    // then this incoming flow must not have a condition
    for (var k = 0; k < incoming.length; k++) {
      var flow = incoming[k];
      var source = flow.source;

      if (!source) continue;

      var sourceOut = source.outgoing || [];
      if (sourceOut.length === 1) {
        if (flowHasCondition(flow)) {
          incomingOk = false;
        }
      }
    }
  }

  var tasks = getElements('bpmn:Task');
  var durationOk = true;
  var resourceOk = true;
  var costOk = true;

  for (var t = 0; t < tasks.length; t++) {
    var bo = tasks[t].businessObject;
    if (bo.duration == null || bo.duration === '') durationOk = false;
    if (!hasResourceCompetencies(bo)) resourceOk = false;
    if (bo.cost == null || bo.cost === '') costOk = false;
  }

  var resourcesOk = (resourcesData.resources || []).length >= 1;

  setStatus('start', startOk);
  setStatus('end', endOk);
  setStatus('xor-opening', openingOk);
  setStatus('xor-closing', closingOk);
  setStatus('xor-incoming', incomingOk);
  setStatus('task-duration', durationOk);
  setStatus('task-resource', resourceOk);
  setStatus('task-cost', costOk);
  setStatus('resources-defined', resourcesOk);
}

function setStatus(rule, ok) {
  var el = document.querySelector('.req-item[data-rule="' + rule + '"]');
  if (!el) return;
  el.classList.remove('ok');
  el.classList.remove('fail');
  el.classList.add(ok ? 'ok' : 'fail');
}

modeler.on('commandStack.changed', checkModel);
modeler.on('import.done', checkModel);


/**
 * Returns null if the diagram is OK for this editor,
 * or an error message string if not
 */
function validateImportedDiagram() {
  var registry = modeler.get('elementRegistry');
  var elements = registry.getAll();

  for (var i = 0; i < elements.length; i++) {
    var el = elements[i];
    var type = el.type;

    // Skip root/canvas helpers that are not real BPMN shapes
    if (!type || type === 'bpmn:Definitions') {
      continue;
    }

    // Labels and connections are fine if type is allowed
    if (!ALLOWED_ELEMENT_TYPES[type]) {
      return 'BPMN structure is incompatible (unsupported element: ' + type + ').';
    }

    // Intermediate catch events must be timer only
    if (type === 'bpmn:IntermediateCatchEvent') {
      var bo = el.businessObject;
      var defs = (bo && bo.eventDefinitions) || [];
      var isTimer = false;
      for (var j = 0; j < defs.length; j++) {
        if (defs[j].$type === 'bpmn:TimerEventDefinition') {
          isTimer = true;
          break;
        }
      }
      // Allow empty defs if sor:timerValue is set
      if (!isTimer && !(bo && bo.timerValue != null && bo.timerValue !== '')) {
        return 'BPMN structure is incompatible (only Intermediate Timer Events are supported).';
      }
    }
  }

  return null;
}

async function start() {
  try {
    await modeler.importXML(emptyXML);
    modeler.get('canvas').zoom('fit-viewport');
    checkModel();
  } catch (err) {
    console.error(err);
  }
}

start();


// BPMN buttons: Save (console), Download (file)
document.getElementById('save-button').addEventListener('click', async function () {
  try {
    var result = await modeler.saveXML({ format: true });
    console.log(result.xml);
    alert('BPMN saved in console (F12)');
  } catch (err) {
    console.error(err);
  }
});

document.getElementById('download-button').addEventListener('click', async function () {
  try {
    var result = await modeler.saveXML({ format: true });
    var blob = new Blob([result.xml], { type: 'application/xml' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'process.bpmn';
    a.click();
    URL.revokeObjectURL(url);
  } catch (err) {
    console.error(err);
  }
});


// Upload BPMN
var bpmnFileInput = document.getElementById('bpmn-file-input');

document.getElementById('upload-button').addEventListener('click', function () {
  bpmnFileInput.click();
});

bpmnFileInput.addEventListener('change', function () {
  var file = bpmnFileInput.files && bpmnFileInput.files[0];
  if (!file) return;

  var reader = new FileReader();
  reader.onload = async function () {
    var xml = reader.result;
    try {
      await modeler.importXML(xml);
      modeler.get('canvas').zoom('fit-viewport');

      var err = validateImportedDiagram();
      if (err) {
        alert(err);
        // Reload empty diagram so user is not stuck with invalid model
        await modeler.importXML(emptyXML);
        modeler.get('canvas').zoom('fit-viewport');
        checkModel();
        bpmnFileInput.value = '';
        return;
      }

      checkModel();
    } catch (e) {
      console.error(e);
      alert('BPMN structure is incompatible (could not parse file).');
      try {
        await modeler.importXML(emptyXML);
        modeler.get('canvas').zoom('fit-viewport');
        checkModel();
      } catch (e2) {
        console.error(e2);
      }
    }
    bpmnFileInput.value = '';
  };
  reader.readAsText(file);
});


// Resources UI

var modal = document.getElementById('resources-modal');
var workersList = document.getElementById('workers-list');
var errorBox = document.getElementById('resources-error');
var fileInput = document.getElementById('resources-file-input');


// temporary list in the modal (until Save is clicked)
var draftWorkers = [];

function openModal() {
  draftWorkers = JSON.parse(JSON.stringify(resourcesData.resources || []));
  if (draftWorkers.length === 0) {
    draftWorkers.push(emptyWorker());
  }
  renderWorkers();
  errorBox.textContent = '';
  modal.classList.remove('hidden');
}

function closeModal() {
  modal.classList.add('hidden');
}

function emptyWorker() {
  return {
    id: 'worker_' + Date.now() + '_' + Math.floor(Math.random() * 1000),
    name: '',
    competencies: [''],
    costPerMinute: '',
    costUnconditional: '',
    maxWorkingSessionDuration: '',
    breakDuration: ''
  };
}

function renderWorkers() {
  workersList.innerHTML = '';

  for (var i = 0; i < draftWorkers.length; i++) {
    (function (index) {
      var w = draftWorkers[index];
      var card = document.createElement('div');
      card.className = 'worker-card';

      var html = '';
      html += '<h3>Worker ' + (index + 1) + '</h3>';

      html += '<div class="worker-row"><label>Name</label>';
      html += '<input data-field="name" data-i="' + index + '" value="' + escapeAttr(w.name) + '" /></div>';

      html += '<div class="worker-row"><label>costPerMinute</label>';
      html += '<input type="number" min="0" step="1" data-field="costPerMinute" data-i="' + index + '" value="' + escapeAttr(w.costPerMinute) + '" /></div>';

      html += '<div class="worker-row"><label>costUnconditional</label>';
      html += '<input type="number" min="0" step="1" data-field="costUnconditional" data-i="' + index + '" value="' + escapeAttr(w.costUnconditional) + '" /></div>';

      html += '<div class="worker-row"><label>maxWorkingSessionDuration</label>';
      html += '<input type="number" min="0" step="1" data-field="maxWorkingSessionDuration" data-i="' + index + '" value="' + escapeAttr(w.maxWorkingSessionDuration) + '" /></div>';

      html += '<div class="worker-row"><label>breakDuration</label>';
      html += '<input type="number" min="0" step="1" data-field="breakDuration" data-i="' + index + '" value="' + escapeAttr(w.breakDuration) + '" /></div>';

      html += '<div class="worker-row"><label>Competencies</label><div class="competencies-box" data-i="' + index + '">';
      for (var c = 0; c < w.competencies.length; c++) {
        html += '<input data-comp="' + c + '" data-i="' + index + '" value="' + escapeAttr(w.competencies[c]) + '" placeholder="e.g. doctor" />';
      }
      html += '<button type="button" data-add-comp="' + index + '">+ competency</button>';
      html += '</div></div>';

      html += '<button type="button" class="remove-worker-btn" data-remove="' + index + '">Remove worker</button>';

      card.innerHTML = html;
      workersList.appendChild(card);
    })(i);
  }

  // listeners
  var inputs = workersList.querySelectorAll('input');
  for (var n = 0; n < inputs.length; n++) {
    inputs[n].addEventListener('input', onWorkerInput);
  }

  var addCompBtns = workersList.querySelectorAll('[data-add-comp]');
  for (var a = 0; a < addCompBtns.length; a++) {
    addCompBtns[a].addEventListener('click', function (e) {
      var idx = parseInt(e.target.getAttribute('data-add-comp'), 10);
      draftWorkers[idx].competencies.push('');
      renderWorkers();
    });
  }

  var removeBtns = workersList.querySelectorAll('[data-remove]');
  for (var r = 0; r < removeBtns.length; r++) {
    removeBtns[r].addEventListener('click', function (e) {
      var idx = parseInt(e.target.getAttribute('data-remove'), 10);
      if (draftWorkers.length <= 1) {
        errorBox.textContent = 'Need at least 1 worker.';
        return;
      }
      draftWorkers.splice(idx, 1);
      renderWorkers();
    });
  }
}

function onWorkerInput(e) {
  var el = e.target;
  var i = parseInt(el.getAttribute('data-i'), 10);
  var field = el.getAttribute('data-field');
  var comp = el.getAttribute('data-comp');

  if (field) {
    draftWorkers[i][field] = el.value;
  }
  if (comp !== null && comp !== undefined) {
    draftWorkers[i].competencies[parseInt(comp, 10)] = el.value;
  }
}

function escapeAttr(v) {
  if (v == null) return '';
  return String(v)
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;');
}

function validateWorkers(list) {
  if (!list || list.length < 1) {
    return 'Need at least 1 worker.';
  }

  for (var i = 0; i < list.length; i++) {
    var w = list[i];
    var label = 'Worker ' + (i + 1);

    if (!w.name || String(w.name).trim() === '') {
      return label + ': name is required.';
    }

    var comps = (w.competencies || []).map(function (c) {
      return String(c || '').trim();
    }).filter(function (c) {
      return c !== '';
    });

    if (comps.length < 1) {
      return label + ': need at least 1 competency.';
    }

    var cost = Number(w.costPerMinute);
    if (w.costPerMinute === '' || isNaN(cost) || !Number.isInteger(cost) || cost < 0) {
      return label + ': costPerMinute must be an integer >= 0.';
    }

    var costU = Number(w.costUnconditional);
    if (w.costUnconditional === '' || isNaN(costU) || !Number.isInteger(costU) || costU < 0) {
      return label + ': costUnconditional must be an integer >= 0.';
    }

    var maxS = Number(w.maxWorkingSessionDuration);
    if (w.maxWorkingSessionDuration === '' || isNaN(maxS) || !Number.isInteger(maxS) || maxS < 0) {
      return label + ': maxWorkingSessionDuration must be an integer >= 0.';
    }

    var br = Number(w.breakDuration);
    if (w.breakDuration === '' || isNaN(br) || !Number.isInteger(br) || br < 0) {
      return label + ': breakDuration must be an integer >= 0.';
    }


  }

  return null;
}

function normalizeWorkers(list) {
  var out = [];
  for (var i = 0; i < list.length; i++) {
    var w = list[i];
    var comps = (w.competencies || []).map(function (c) {
      return String(c || '').trim();
    }).filter(function (c) {
      return c !== '';
    });

    out.push({
      id: w.id || ('worker_' + i),
      name: String(w.name).trim(),
      competencies: comps,
      costPerMinute: Number(w.costPerMinute),
      costUnconditional: Number(w.costUnconditional),
      maxWorkingSessionDuration: Number(w.maxWorkingSessionDuration),
      breakDuration: Number(w.breakDuration)
    });


  }
  return out;
}

function validateImportedJson(data) {
  if (!data || typeof data !== 'object') {
    return 'JSON must be an object.';
  }
  if (!Array.isArray(data.resources)) {
    return 'JSON must have a "resources" array.';
  }
  return validateWorkers(data.resources);
}

document.getElementById('resources-button').addEventListener('click', openModal);
document.getElementById('close-resources-btn').addEventListener('click', closeModal);
document.getElementById('add-worker-btn').addEventListener('click', function () {
  draftWorkers.push(emptyWorker());
  renderWorkers();
});

document.getElementById('save-resources-btn').addEventListener('click', function () {
  var err = validateWorkers(draftWorkers);
  if (err) {
    errorBox.textContent = err;
    return;
  }

  resourcesData = {
    resources: normalizeWorkers(draftWorkers)
  };

  localStorage.setItem('sor_resources', JSON.stringify(resourcesData));
  errorBox.textContent = '';
  closeModal();
  checkModel();


  // to refresh properties panel if a Task is selected
  // simple way: small refresh of selection
  try {
    var selection = modeler.get('selection');
    var selected = selection.get();
    if (selected && selected.length) {
      selection.select(null);
      selection.select(selected[0]);
    }
  } catch (e) {}
});

document.getElementById('download-resources-btn').addEventListener('click', function () {
  var err = validateWorkers(draftWorkers);
  if (err) {
    errorBox.textContent = err;
    return;
  }
  var data = { resources: normalizeWorkers(draftWorkers) };
  var blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  var url = URL.createObjectURL(blob);
  var a = document.createElement('a');
  a.href = url;
  a.download = 'resources.json';
  a.click();
  URL.revokeObjectURL(url);
});

document.getElementById('load-resources-btn').addEventListener('click', function () {
  fileInput.click();
});

fileInput.addEventListener('change', function () {
  var file = fileInput.files && fileInput.files[0];
  if (!file) return;

  var reader = new FileReader();
  reader.onload = function () {
    try {
      var data = JSON.parse(reader.result);
      var err = validateImportedJson(data);
      if (err) {
        errorBox.textContent = 'Invalid JSON: ' + err;
        return;
      }

      draftWorkers = data.resources.map(function (w, idx) {
        return {
          id: w.id || ('worker_' + idx),
          name: w.name || '',
          competencies: (w.competencies && w.competencies.length) ? w.competencies.slice() : [''],
          costPerMinute: w.costPerMinute,
          costUnconditional: w.costUnconditional != null ? w.costUnconditional : '',
          maxWorkingSessionDuration: w.maxWorkingSessionDuration,
          breakDuration: w.breakDuration
        };
      });

      errorBox.textContent = '';
      renderWorkers();
    } catch (e) {
      errorBox.textContent = 'Could not parse JSON file.';
    }
  };
  reader.readAsText(file);
  fileInput.value = '';
});