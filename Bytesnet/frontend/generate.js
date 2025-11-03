const BACKEND_IP = 'http://localhost:8000/'
let companyTemplate

async function fetchJson(path) {
    return fetch(BACKEND_IP + path).then(async response => ({json: await response.json(), response}))
        .then(result => {
            if (result.response.ok) return result.json; else {
                const error = new Error(`Json fetch failed`)
                error.body = result.json
                error.response = result.response
                throw error
            }
        })
}

async function addCompany(company) {
    $('#company-tabs').append(`<li class="nav-item" role="presentation"> 
            <button class="nav-link"
                    id="${company.id}-tab"
                    data-bs-toggle="tab"
                    data-bs-target="#company-${company.id}, #${company.id}-name" 
                    type="button"
                    role="tab"
                    aria-controls="company-${company.id} ${company.id}-name" 
                    aria-selected="false">
                ${company.name}
            </button>
        </li>`)

    const companyNode = $(eval(`\`${companyTemplate}\``))

    // don't compare bytesnet to bytesnet
    if (company.id === 'bytesnet') {
        const comparison = companyNode.find('.comparison')
        const nodes = comparison.find('th:nth-child(2), td:nth-child(2)')
        nodes.css('display', 'none')
        comparison.prepend(
            '<div class="alert alert-warning" role="alert">Go to another tab so see actual comparisons</div>')
    }

    $('#company-tables').append(companyNode)
    companyNode.find('form').validate()

    return addPaths(company, companyNode)
}

async function addPaths(company, companyNode) {

    let enums
    try {
        enums = await fetchJson(`${company.id}/enumerations`)
    } catch (ignored) {
        enums = []
    }

    company.paths.forEach(path => {
        const pathEnums = enums[path.id.slice(company.id.length + 1)]
        addPath(company, companyNode, path, pathEnums)
    })
}

function addPath(company, companyNode, path, pathEnums) {

    const pathId = path.id.slice(company.id.length + 2).replaceAll('/', '-')
    const pathTable = $(`<table class="table table-hover table-sm">
            <thead><tr><th colspan="4"><b>${path.description.replaceAll('\n', '<br/>')}</b></th></tr></thead>
            <tbody data-path="${pathId}"></tbody>
        </table>`)

    companyNode.find('.path-tables').append(pathTable)
    pathTable.wrap(`<tr><td colspan="4" class="desc"></td></tr>`)

    path.parameters.forEach(parameter => addParameter(parameter, company.id, pathId, pathTable, pathEnums))
}

function addParameter(parameter, companyId, pathId, pathTable, pathEnums) {

    let inputType
    let inputClass = ''
    switch (parameter.schema.type) {
        case 'integer':
        case 'number':
            inputType = 'number'
            inputClass = 'form-control form-control-sm'
            break
        case 'boolean':
            inputType = 'checkbox'
            inputClass = 'form-check-input'
            break
        case 'string':
            inputType = 'text'
            inputClass = 'form-control form-control-sm'
            break
    }

    let field
    const name = `${companyId}-${pathId}-${parameter.name}`

    if (pathEnums && pathEnums[parameter.name]) {
        field = $(`<select class="form-select form-select-sm" data-type="${inputType}" data-name="${name}"/>`)
        pathEnums[parameter.name].forEach(inputEnum => field.append(`<option>${inputEnum}</option>`))
    } else {
        field = $(`<input type="${inputType}" class="${inputClass}" data-name="${name}"/>`)
        if (parameter.required) field.prop('required', true)
        if (inputType === 'number') field.prop('min', 0)
    }

    const tableRow = $(`<tr><td>${parameter.schema.title}</td><td></td><td></td></tr>`)
    tableRow.find(`:nth-child(2)`).append(field)
    pathTable.append(tableRow)
}
