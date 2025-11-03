async function refresh() {
    const company = $('#company-tabs button.active').prop('id').replace('-tab', '')
    setResults('bytesnet', await getResults('bytesnet'))
    setResults(company, await getResults(company))
}

async function getResults(company) {

    const results = []

    $(`#company-${company} .path-tables table tbody`).each((i, table) => {

        const path = $(table).data('path')
        const endpoint = `${company}/${path.replaceAll('-', '/')}`
        const properties = $(table).find('tr').toArray().map(row => $(row)).map(row => {
            const value = getFieldValue(row)
            const name = row.find('input, select').data('name')
            return `${name.slice(name.lastIndexOf('-') + 1)}=${value}`
        }).filter(property => !property.includes('undefined'))

        results.push(fetchJson(`${endpoint}?${properties.join('&')}`)
            .then(json => ({description: json.price_description, price: json.total_price, selected: {path, json}}))
            .catch(e => ({cost: 0, node: getError(endpoint, e)})))
    })

    return (await Promise.all(results)).filter(result => result !== undefined)
}

function getFieldValue(row) {

    const input = row.find('input')

    if (input.length) {
        const value = input.val()

        if (value === '') return undefined

        switch (input.prop('type')) {
            case 'number':
                return value
            case 'checkbox':
                return input.prop('checked')
            default:
                return `"${value}"`
        }
    } else return row.find('select').val()
}

function getError(name, e) {

    const error = $(`<b class="text-danger">'${name}' failed<br/>${e} </b>`)

    if (e.response) {
        const button = $(`
        <button type="button" data-bs-toggle="popover">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="red" class="bi bi-info-circle-fill" viewBox="0 0 16 16"> <path d="M8 16A8 8 0 1 0 8 0a8 8 0 0 0 0 16zm.93-9.412-1 4.705c-.07.34.029.533.304.533.194 0 .487-.07.686-.246l-.088.416c-.287.346-.92.598-1.465.598-.703 0-1.002-.422-.808-1.319l.738-3.468c.064-.293.006-.399-.287-.47l-.451-.081.082-.381 2.29-.287zM8 5.5a1 1 0 1 1 0-2 1 1 0 0 1 0 2z"/></svg>
        </button>`)

        new bootstrap.Popover(button, {
            trigger: 'focus', title: `Error ${e.response.status}`, content: e.body.detail
        })
        error.append(button)
    }

    return error
}

function setResults(company, results) {

    const summary = $(`.${company}-summary`)
    summary.html('')
    results.forEach(result => {
        if (result.node) {
            summary.append(result.node)
            result.node.wrap(`<li></li>`)
        } else if (result.description) result.description.split('\n').filter(line => line)
            .forEach(line => summary.append(`<li>${line}</li>`))

        if (result.selected) {
            const name = `${company}-${result.selected.path}-`
            const fields = $(`#company-${company} input[data-name^="${name}"], select[data-name^="${name}"]`)
            fields.each((i, field) => {
                const fullName = $(field).data('name')
                const fieldName = fullName.replace(name, '')
                if (result.selected.json[fieldName]) {
                    $(field).parent().parent().children(':nth-child(3)').html(result.selected.json[fieldName])
                }
            })
        }
    })

    $(`.${company}-total`).html(results.reduce((acc, result) => {
        if (result.price) acc += result.price
        return acc
    }, 0).toFixed(2))
}

function filterPath(path, company) {
    return path[0].includes(company[0]) && path[1].get?.parameters !== undefined && path[1].get.parameters.length !== 0
}

function parsePath(path) {
    const pathObject = {
        id: path[0]
    }

    Object.entries(path[1].get).forEach(entry => pathObject[entry[0]] = entry[1])

    return pathObject
}

function parseCompany(company, api) {
    return {
        id: company[0],
        name: company[1].name,
        paths: Object.entries(api.paths).filter(path => filterPath(path, company)).map(path => parsePath(path))
    }
}

$(document).ready(async () => {

    companyTemplate = await fetch('company.html').then(response => response.text())
    const api = await fetchJson('openapi.json')

    // add dynamic content for all companies
    Object.entries(await fetchJson('')).map(company => parseCompany(company, api)).forEach(addCompany)

    // make sure the first tab is selected and shown
    const firstCompany = $('#company-tabs li:first-child button')
    firstCompany.addClass('active')
    firstCompany.prop('aria-selected', 'true')

    $('#company-tables > div:first-child').addClass('show active')
    $('#company-name > div:first-child').addClass('show active')

    $('.refresh').click(refresh)
    $('form').submit(e => {
        e.preventDefault();
        window.history.back();
    });
})
