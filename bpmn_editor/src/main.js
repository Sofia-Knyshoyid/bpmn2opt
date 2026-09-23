import BpmnModeler from 'bpmn-js/lib/Modeler';
import {
  BpmnPropertiesPanelModule,
  BpmnPropertiesProviderModule
} from 'bpmn-js-properties-panel';

import CustomPaletteProvider from './custom/CustomPaletteProvider';
import SorPropertiesProvider from './custom/properties/SorPropertiesProvider';
import sorModdle from './custom/sor.json';

import 'bpmn-js/dist/assets/diagram-js.css';
import 'bpmn-js/dist/assets/bpmn-js.css';
import 'bpmn-js/dist/assets/bpmn-font/css/bpmn-embedded.css';
import '@bpmn-io/properties-panel/assets/properties-panel.css';
import './app.css';

const emptyXML = `<?xml version="1.0" encoding="UTF-8"?>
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

const modeler = new BpmnModeler({
  container: '#canvas',
  propertiesPanel: {
    parent: '#properties'
  },
  additionalModules: [
    BpmnPropertiesPanelModule,
    BpmnPropertiesProviderModule,
    {
      __init__: ['paletteProvider', 'sorPropertiesProvider'],
      paletteProvider: ['type', CustomPaletteProvider],
      sorPropertiesProvider: ['type', SorPropertiesProvider]
    }
  ],
//   moddleExtensions: {
//     sor: sorModdle
//   }
});


function getElementsByType(elementRegistry, type) {
  return elementRegistry.filter(el => el.type === type);
}

function hasCondition(flow) {
  const bo = flow.businessObject;
  return !!(bo.conditionExpression && bo.conditionExpression.body);
}

function validateModel() {
  const elementRegistry = modeler.get('elementRegistry');

  // Exactly 1 Start Event
  const starts = getElementsByType(elementRegistry, 'bpmn:StartEvent');
  const startOk = starts.length === 1;

  // Exactly 1 End Event
  const ends = getElementsByType(elementRegistry, 'bpmn:EndEvent');
  const endOk = ends.length === 1;

  // XOR: all outgoing flows except one must have a condition
  const xors = getElementsByType(elementRegistry, 'bpmn:ExclusiveGateway');
  let xorOk = true;
  xors.forEach(xor => {
    const outgoing = xor.outgoing || [];
    if (outgoing.length <= 1) return; // no need to check if 0 or 1 outgoing flows

    const withCondition = outgoing.filter(hasCondition).length;
    // we expect exactly n-1 conditions for n outgoing flows (one branch is "else")
    if (withCondition !== outgoing.length - 1) {
      xorOk = false;
    }
  });

  const tasks = getElementsByType(elementRegistry, 'bpmn:Task');
  let durationOk = true;
  let resourceOk = true;
  let costOk = true;

  tasks.forEach(task => {
    const bo = task.businessObject;
    if (bo.duration == null || bo.duration === '') durationOk = false;
    if (!bo.requiredResource) resourceOk = false;
    if (bo.cost == null || bo.cost === '') costOk = false;
  });

  updateRequirement('start', startOk);
  updateRequirement('end', endOk);
  updateRequirement('xor-conditions', xorOk);
  updateRequirement('task-duration', durationOk);
  updateRequirement('task-resource', resourceOk);
  updateRequirement('task-cost', costOk);
}

function updateRequirement(rule, ok) {
  const el = document.querySelector(`.req-item[data-rule="${rule}"]`);
  if (!el) return;
  el.classList.remove('ok', 'fail');
  el.classList.add(ok ? 'ok' : 'fail');
}

modeler.on('commandStack.changed', validateModel);
modeler.on('import.done', validateModel);


async function init() {
  try {
    await modeler.importXML(emptyXML);
    modeler.get('canvas').zoom('fit-viewport');
    validateModel();
  } catch (err) {
    console.error('Error importing XML', err);
  }
}

init();

// Кнопки
document.getElementById('save-button').addEventListener('click', async () => {
  try {
    const { xml } = await modeler.saveXML({ format: true });
    console.log(xml);
    alert('BPMN сохранён в консоль (F12)');
  } catch (err) {
    console.error(err);
  }
});

document.getElementById('download-button').addEventListener('click', async () => {
  try {
    const { xml } = await modeler.saveXML({ format: true });
    const blob = new Blob([xml], { type: 'application/xml' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'process.bpmn';
    a.click();
    URL.revokeObjectURL(url);
  } catch (err) {
    console.error(err);
  }
});